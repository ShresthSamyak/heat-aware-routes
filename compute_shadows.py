"""
Shadow Computation Pipeline
============================

Production ETL pipeline for computing building shadows and storing in PostGIS.

Features:
- Batch loading from PostGIS
- Multiprocessing for parallel computation
- Checkpoint/resume support
- Progress logging and monitoring
- Memory efficient streaming
- Error handling and retries

Usage:
    python compute_shadows.py --config config/shadow_pipeline.yaml
    python compute_shadows.py --config config/shadow_pipeline.yaml --resume
    python compute_shadows.py --config config/shadow_pipeline.yaml --date 2026-01-27
"""

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime, time as dt_time, timedelta
from multiprocessing import Pool, cpu_count, Manager
from pathlib import Path
from typing import List, Dict, Tuple, Optional
import gc

import psycopg2
from psycopg2 import pool, extras
import pytz
import yaml
from shapely import wkb, wkt
from shapely.geometry import Polygon

# Import our modules
from sun import get_sun_position
from shadow_engine import calculate_shadow


class ShadowPipeline:
    """Main pipeline orchestrator for shadow computation."""
    
    def __init__(self, config_path: str):
        """
        Initialize pipeline with configuration.
        
        Args:
            config_path: Path to YAML configuration file.
        """
        self.config = self._load_config(config_path)
        self.logger = self._setup_logging()
        self.checkpoint = self._load_checkpoint()
        self.db_pool = None
        self.stats = {
            'buildings_processed': 0,
            'shadows_computed': 0,
            'shadows_skipped': 0,
            'errors': 0,
            'start_time': None,
            'end_time': None
        }
    
    def _load_config(self, config_path: str) -> Dict:
        """Load configuration from YAML file."""
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        
        # Override with environment variables
        if 'POSTGRES_PASSWORD' in os.environ:
            config['database']['password'] = os.environ['POSTGRES_PASSWORD']
        
        # Auto-detect CPU count if workers = 0
        if config['processing']['workers'] == 0:
            config['processing']['workers'] = cpu_count()
        
        return config
    
    def _setup_logging(self) -> logging.Logger:
        """Setup logging configuration."""
        log_config = self.config['logging']
        
        # Create logs directory if needed
        if log_config.get('file'):
            log_dir = Path(log_config['file']).parent
            log_dir.mkdir(parents=True, exist_ok=True)
        
        # Configure logging
        logging.basicConfig(
            level=getattr(logging, log_config['level']),
            format=log_config['format'],
            handlers=[
                logging.FileHandler(log_config['file']) if log_config.get('file') else logging.StreamHandler(),
                logging.StreamHandler()  # Always log to console too
            ]
        )
        
        logger = logging.getLogger('ShadowPipeline')
        return logger
    
    def _load_checkpoint(self) -> Dict:
        """Load checkpoint from file if exists."""
        checkpoint_file = self.config['checkpoint']['file']
        
        if not self.config['processing']['resume']:
            return {'completed_buildings': set(), 'last_updated': None}
        
        if os.path.exists(checkpoint_file):
            try:
                with open(checkpoint_file, 'r') as f:
                    data = json.load(f)
                    # Convert list back to set
                    data['completed_buildings'] = set(data.get('completed_buildings', []))
                    self.logger.info(f"Loaded checkpoint: {len(data['completed_buildings'])} buildings already processed")
                    return data
            except Exception as e:
                self.logger.warning(f"Failed to load checkpoint: {e}. Starting fresh.")
        
        return {'completed_buildings': set(), 'last_updated': None}
    
    def _save_checkpoint(self):
        """Save checkpoint to file."""
        checkpoint_file = self.config['checkpoint']['file']
        checkpoint_dir = Path(checkpoint_file).parent
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        
        try:
            data = {
                'completed_buildings': list(self.checkpoint['completed_buildings']),
                'last_updated': datetime.now().isoformat(),
                'stats': self.stats
            }
            
            # Write to temp file then rename (atomic operation)
            temp_file = checkpoint_file + '.tmp'
            with open(temp_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            os.replace(temp_file, checkpoint_file)
            self.logger.debug(f"Checkpoint saved: {len(data['completed_buildings'])} buildings")
        
        except Exception as e:
            self.logger.error(f"Failed to save checkpoint: {e}")
    
    def _create_db_pool(self):
        """Create database connection pool."""
        db_config = self.config['database']
        pool_config = db_config['pool']
        
        self.db_pool = psycopg2.pool.ThreadedConnectionPool(
            minconn=pool_config['min_connections'],
            maxconn=pool_config['max_connections'],
            host=db_config['host'],
            port=db_config['port'],
            database=db_config['name'],
            user=db_config['user'],
            password=db_config.get('password', ''),
            connect_timeout=pool_config['connection_timeout']
        )
        
        self.logger.info(f"Database connection pool created ({pool_config['min_connections']}-{pool_config['max_connections']} connections)")
    
    def _get_connection(self):
        """Get connection from pool."""
        if self.db_pool is None:
            self._create_db_pool()
        return self.db_pool.getconn()
    
    def _return_connection(self, conn):
        """Return connection to pool."""
        if self.db_pool:
            self.db_pool.putconn(conn)
    
    def _generate_time_buckets(self, date: datetime.date) -> List[datetime]:
        """
        Generate 15-minute time buckets for a given date.
        
        Args:
            date: Date to generate buckets for.
            
        Returns:
            List of timezone-aware datetime objects.
        """
        tz = pytz.timezone(self.config['time']['timezone'])
        start_hour = self.config['time']['start_hour']
        end_hour = self.config['time']['end_hour']
        interval = self.config['time']['interval_minutes']
        
        buckets = []
        current = datetime.combine(date, dt_time(start_hour, 0, 0))
        current = tz.localize(current)
        end = datetime.combine(date, dt_time(end_hour, 0, 0))
        end = tz.localize(end)
        
        while current <= end:
            buckets.append(current)
            current += timedelta(minutes=interval)
        
        return buckets
    
    def load_buildings_batch(self, offset: int, limit: int) -> List[Dict]:
        """
        Load a batch of buildings from PostGIS.
        
        Args:
            offset: Starting offset.
            limit: Number of buildings to load.
            
        Returns:
            List of building dictionaries.
        """
        conn = self._get_connection()
        try:
            cur = conn.cursor(cursor_factory=extras.RealDictCursor)
            
            # Query with effective height (OSM or ML predicted)
            query = """
                SELECT 
                    b.id,
                    b.geom,
                    b.height_meters,
                    COALESCE(b.height_meters, ml.predicted_height_meters) as effective_height,
                    CASE 
                        WHEN b.height_meters IS NOT NULL THEN 'osm'
                        WHEN ml.predicted_height_meters IS NOT NULL THEN 'ml'
                        ELSE 'unknown'
                    END as height_source
                FROM buildings b
                LEFT JOIN LATERAL (
                    SELECT predicted_height_meters
                    FROM building_heights_ml
                    WHERE building_id = b.id
                    ORDER BY confidence_score DESC
                    LIMIT 1
                ) ml ON TRUE
                WHERE COALESCE(b.height_meters, ml.predicted_height_meters) IS NOT NULL
                ORDER BY b.id
                LIMIT %s OFFSET %s
            """
            
            cur.execute(query, (limit, offset))
            buildings = []
            
            for row in cur.fetchall():
                # Convert WKB to Shapely geometry
                geom_wkb = bytes(row['geom'])
                footprint = wkb.loads(geom_wkb)
                
                buildings.append({
                    'id': row['id'],
                    'footprint': footprint,
                    'height': float(row['effective_height']),
                    'height_source': row['height_source']
                })
            
            cur.close()
            return buildings
        
        finally:
            self._return_connection(conn)
    
    def get_total_buildings_count(self) -> int:
        """Get total number of buildings with height data."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            
            query = """
                SELECT COUNT(*) 
                FROM buildings b
                LEFT JOIN building_heights_ml ml ON ml.building_id = b.id
                WHERE COALESCE(b.height_meters, ml.predicted_height_meters) IS NOT NULL
            """
            
            cur.execute(query)
            count = cur.fetchone()[0]
            cur.close()
            
            return count
        
        finally:
            self._return_connection(conn)
    
    def compute_building_shadows(self, building: Dict, time_buckets: List[datetime]) -> List[Dict]:
        """
        Compute shadows for a building at all time buckets.
        
        Args:
            building: Building dictionary.
            time_buckets: List of datetimes to compute shadows for.
            
        Returns:
            List of shadow result dictionaries.
        """
        results = []
        lat = self.config['geographic']['latitude']
        lon = self.config['geographic']['longitude']
        min_elevation = self.config['shadow']['min_sun_elevation']
        
        for dt in time_buckets:
            try:
                # Get sun position
                sun = get_sun_position(lat, lon, dt)
                
                # Skip if sun too low (nighttime)
                if sun['elevation'] < min_elevation:
                    continue
                
                # Calculate shadow
                shadow = calculate_shadow(
                    building['footprint'],
                    building['height'],
                    sun['azimuth'],
                    sun['elevation'],
                    validate=False  # Already validated
                )
                
                # Skip empty shadows
                if shadow.is_empty:
                    continue
                
                results.append({
                    'building_id': building['id'],
                    'shadow_geom': shadow,
                    'date': dt.date(),
                    'time_bucket': dt.time(),
                    'solar_altitude': sun['elevation'],
                    'solar_azimuth': sun['azimuth'],
                    'shadow_length_meters': None,  # Could calculate if needed
                })
            
            except Exception as e:
                self.logger.error(f"Error computing shadow for building {building['id']} at {dt}: {e}")
                self.stats['errors'] += 1
        
        return results
    
    def store_shadows_batch(self, shadows: List[Dict]):
        """
        Store shadows in database in batch.
        
        Args:
            shadows: List of shadow dictionaries.
        """
        if not shadows:
            return
        
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            
            # Prepare insert query
            query = """
                INSERT INTO shadow_polygons 
                (building_id, shadow_geom, date, time_bucket, solar_altitude, solar_azimuth, shadow_length_meters)
                VALUES %s
                ON CONFLICT DO NOTHING
            """
            
            # Prepare values
            values = []
            for shadow in shadows:
                values.append((
                    shadow['building_id'],
                    wkb.dumps(shadow['shadow_geom'], hex=True, srid=self.config['geographic']['srid']),
                    shadow['date'],
                    shadow['time_bucket'],
                    shadow['solar_altitude'],
                    shadow['solar_azimuth'],
                    shadow['shadow_length_meters']
                ))
            
            # Execute batch insert
            extras.execute_values(cur, query, values)
            conn.commit()
            cur.close()
            
            self.stats['shadows_computed'] += len(shadows)
            
        except Exception as e:
            conn.rollback()
            self.logger.error(f"Error storing shadows: {e}")
            self.stats['errors'] += 1
            raise
        
        finally:
            self._return_connection(conn)
    
    def process_building_worker(self, args: Tuple) -> Tuple[int, int, int]:
        """
        Worker function for multiprocessing.
        
        Args:
            args: Tuple of (building, time_buckets)
            
        Returns:
            Tuple of (building_id, shadows_computed, errors)
        """
        building, time_buckets = args
        
        try:
            # Compute shadows
            shadows = self.compute_building_shadows(building, time_buckets)
            
            # Store shadows
            if shadows:
                self.store_shadows_batch(shadows)
            
            return (building['id'], len(shadows), 0)
        
        except Exception as e:
            logging.error(f"Worker error for building {building['id']}: {e}")
            return (building['id'], 0, 1)
    
    def run(self, target_date: Optional[str] = None):
        """
        Run the shadow computation pipeline.
        
        Args:
            target_date: Optional date string (YYYY-MM-DD) to process. If None, uses config range.
        """
        self.logger.info("=" * 70)
        self.logger.info("Shadow Computation Pipeline - Starting")
        self.logger.info("=" * 70)
        
        self.stats['start_time'] = datetime.now()
        
        # Determine date range
        if target_date:
            start_date = end_date = datetime.strptime(target_date, '%Y-%m-%d').date()
        else:
            start_date = datetime.strptime(self.config['time']['start_date'], '%Y-%m-%d').date()
            end_date = datetime.strptime(self.config['time']['end_date'], '%Y-%m-%d').date()
        
        self.logger.info(f"Date range: {start_date} to {end_date}")
        
        # Generate time buckets for all dates
        all_time_buckets = []
        current_date = start_date
        while current_date <= end_date:
            all_time_buckets.extend(self._generate_time_buckets(current_date))
            current_date += timedelta(days=1)
        
        self.logger.info(f"Time buckets: {len(all_time_buckets)} ({self.config['time']['interval_minutes']} min intervals)")
        
        # Get total buildings
        total_buildings = self.get_total_buildings_count()
        max_buildings = self.config['processing'].get('max_buildings', 0)
        if max_buildings > 0:
            total_buildings = min(total_buildings, max_buildings)
        
        self.logger.info(f"Total buildings to process: {total_buildings}")
        self.logger.info(f"Batch size: {self.config['processing']['batch_size']}")
        self.logger.info(f"Workers: {self.config['processing']['workers']}")
        
        # Process buildings in batches
        batch_size = self.config['processing']['batch_size']
        checkpoint_interval = self.config['processing']['checkpoint_interval']
        offset = 0
        
        while offset < total_buildings:
            # Load batch
            buildings = self.load_buildings_batch(offset, batch_size)
            
            if not buildings:
                break
            
            # Filter out already completed (if resuming)
            if self.config['processing']['resume']:
                buildings = [b for b in buildings if b['id'] not in self.checkpoint['completed_buildings']]
            
            if not buildings:
                offset += batch_size
                continue
            
            self.logger.info(f"Processing batch: {offset}-{offset+len(buildings)} ({len(buildings)} buildings)")
            
            # Prepare worker args
            worker_args = [(b, all_time_buckets) for b in buildings]
            
            # Process with multiprocessing
            with Pool(processes=self.config['processing']['workers']) as pool:
                results = pool.map(self.process_building_worker, worker_args)
            
            # Update stats and checkpoint
            for building_id, shadows_computed, errors in results:
                self.checkpoint['completed_buildings'].add(building_id)
                self.stats['buildings_processed'] += 1
                
                # Log progress
                if self.stats['buildings_processed'] % self.config['logging']['performance']['log_every_n_buildings'] == 0:
                    elapsed = (datetime.now() - self.stats['start_time']).total_seconds()
                    rate = self.stats['buildings_processed'] / elapsed if elapsed > 0 else 0
                    eta = (total_buildings - self.stats['buildings_processed']) / rate if rate > 0 else 0
                    
                    self.logger.info(
                        f"Progress: {self.stats['buildings_processed']}/{total_buildings} "
                        f"({100*self.stats['buildings_processed']/total_buildings:.1f}%) | "
                        f"Rate: {rate:.1f} buildings/sec | "
                        f"ETA: {timedelta(seconds=int(eta))}"
                    )
            
            # Save checkpoint periodically
            if self.stats['buildings_processed'] % checkpoint_interval == 0:
                self._save_checkpoint()
            
            # Garbage collection
            if self.stats['buildings_processed'] % self.config['memory']['gc_interval'] == 0:
                gc.collect()
            
            offset += batch_size
        
        # Final checkpoint
        self._save_checkpoint()
        
        # Summary
        self.stats['end_time'] = datetime.now()
        elapsed = (self.stats['end_time'] - self.stats['start_time']).total_seconds()
        
        self.logger.info("=" * 70)
        self.logger.info("Shadow Computation Pipeline - Complete")
        self.logger.info("=" * 70)
        self.logger.info(f"Buildings processed: {self.stats['buildings_processed']}")
        self.logger.info(f"Shadows computed: {self.stats['shadows_computed']}")
        self.logger.info(f"Errors: {self.stats['errors']}")
        self.logger.info(f"Duration: {timedelta(seconds=int(elapsed))}")
        self.logger.info(f"Average rate: {self.stats['buildings_processed']/elapsed:.2f} buildings/sec")
        self.logger.info("=" * 70)
    
    def cleanup(self):
        """Cleanup resources."""
        if self.db_pool:
            self.db_pool.closeall()
            self.logger.info("Database connections closed")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='Shadow Computation Pipeline')
    parser.add_argument('--config', '-c', required=True, help='Path to config YAML file')
    parser.add_argument('--date', '-d', help='Specific date to process (YYYY-MM-DD)')
    parser.add_argument('--resume', '-r', action='store_true', help='Resume from checkpoint')
    args = parser.parse_args()
    
    # Create pipeline
    pipeline = ShadowPipeline(args.config)
    
    # Override resume flag if provided
    if args.resume:
        pipeline.config['processing']['resume'] = True
    
    try:
        # Run pipeline
        pipeline.run(target_date=args.date)
    
    except KeyboardInterrupt:
        pipeline.logger.warning("Pipeline interrupted by user")
        pipeline._save_checkpoint()
        sys.exit(1)
    
    except Exception as e:
        pipeline.logger.exception(f"Pipeline failed with error: {e}")
        pipeline._save_checkpoint()
        sys.exit(1)
    
    finally:
        pipeline.cleanup()


if __name__ == '__main__':
    main()
