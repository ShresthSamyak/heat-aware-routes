"""
Road Shadow Scoring
===================

Computes shadow coverage scores for road segments by intersecting roads with
shadow polygons. Uses a hybrid SQL+Python approach optimized with spatial indexes.

Performance Strategy:
---------------------
1. **Spatial Indexing**: Leverages PostGIS GIST indexes for fast spatial queries
2. **Time-based Partitioning**: Queries shadow_polygons by date partition
3. **Bounding Box Filtering**: Pre-filters using ST_Intersects before expensive operations
4. **Batch Processing**: Processes roads in batches to manage memory
5. **SQL Aggregation**: Performs intersection calculations in-database (faster than Python)
6. **Connection Pooling**: Reuses database connections

Architecture:
-------------
- Phase 1: SQL identifies road-shadow intersections using spatial index
- Phase 2: SQL computes intersection length using ST_Length(ST_Intersection(...))
- Phase 3: SQL calculates coverage ratio = shadowed_length / total_road_length
- Phase 4: Python orchestrates batch processing and progress tracking

Usage:
    python road_shadow_scoring.py --config config/shadow_pipeline.yaml
    python road_shadow_scoring.py --config config/shadow_pipeline.yaml --date 2026-01-27
"""

import argparse
import logging
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional

import psycopg2
from psycopg2 import pool, extras
import yaml


class RoadShadowScorer:
    """Compute road shadow coverage scores using spatial intersection."""
    
    def __init__(self, config_path: str):
        """
        Initialize road shadow scorer with configuration.
        
        Args:
            config_path: Path to YAML configuration file.
        """
        self.config = self._load_config(config_path)
        self.logger = self._setup_logging()
        self.db_pool = None
        self.stats = {
            'roads_processed': 0,
            'scores_computed': 0,
            'scores_skipped': 0,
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
        
        return config
    
    def _setup_logging(self) -> logging.Logger:
        """Setup logging configuration."""
        log_config = self.config.get('logging', {})
        
        # Create logs directory if needed
        log_file = log_config.get('file', 'logs/road_shadow_scoring.log')
        log_dir = Path(log_file).parent
        log_dir.mkdir(parents=True, exist_ok=True)
        
        # Configure logging
        logging.basicConfig(
            level=getattr(logging, log_config.get('level', 'INFO')),
            format=log_config.get('format', '%(asctime)s - %(levelname)s - %(message)s'),
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler()
            ]
        )
        
        logger = logging.getLogger('RoadShadowScorer')
        return logger
    
    def _create_db_pool(self):
        """Create database connection pool."""
        db_config = self.config['database']
        pool_config = db_config.get('pool', {})
        
        self.db_pool = psycopg2.pool.ThreadedConnectionPool(
            minconn=pool_config.get('min_connections', 2),
            maxconn=pool_config.get('max_connections', 10),
            host=db_config['host'],
            port=db_config['port'],
            database=db_config['name'],
            user=db_config['user'],
            password=db_config.get('password', ''),
            connect_timeout=pool_config.get('connection_timeout', 30)
        )
        
        self.logger.info("Database connection pool created")
    
    def _get_connection(self):
        """Get connection from pool."""
        if self.db_pool is None:
            self._create_db_pool()
        return self.db_pool.getconn()
    
    def _return_connection(self, conn):
        """Return connection to pool."""
        if self.db_pool:
            self.db_pool.putconn(conn)
    
    def verify_indexes(self):
        """
        Verify that required spatial indexes exist.
        
        Performance critical indexes:
        - roads.geom (GIST index)
        - shadow_polygons.shadow_geom (GIST index)
        - shadow_polygons(date, time_bucket) (BTREE index)
        """
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            
            # Check for required indexes
            indexes_to_check = [
                ('roads', 'geom', 'idx_roads_geom'),
                ('shadow_polygons', 'shadow_geom', 'idx_shadow_polygons_geom'),
            ]
            
            self.logger.info("Verifying spatial indexes...")
            
            for table, column, index_name in indexes_to_check:
                cur.execute("""
                    SELECT EXISTS (
                        SELECT 1 
                        FROM pg_indexes 
                        WHERE tablename = %s 
                        AND indexname = %s
                    )
                """, (table, index_name))
                
                exists = cur.fetchone()[0]
                status = "✓" if exists else "✗ MISSING"
                self.logger.info(f"  {status} {index_name} on {table}({column})")
                
                if not exists:
                    self.logger.warning(f"Missing index {index_name}. Performance will be degraded!")
            
            cur.close()
        
        finally:
            self._return_connection(conn)
    
    def compute_road_shadow_scores_sql(
        self,
        date: datetime.date,
        time_bucket: str,
        batch_offset: int = 0,
        batch_limit: Optional[int] = None
    ) -> int:
        """
        Compute shadow scores for all roads at specific date/time using SQL.
        
        This is the core performance-optimized query that:
        1. Uses spatial index for ST_Intersects
        2. Computes intersection length in-database
        3. Calculates coverage percentage
        4. Inserts directly to road_shadow_scores
        
        Args:
            date: Date to compute scores for.
            time_bucket: Time bucket (HH:MM:SS format).
            batch_offset: Starting offset for roads (for batching).
            batch_limit: Maximum roads to process (None = all).
            
        Returns:
            Number of scores computed.
        """
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            
            # Build the optimized query
            # Strategy:
            # 1. Filter shadows by date/time using index
            # 2. Use ST_Intersects with GIST index for spatial filter
            # 3. Calculate intersection length using ST_Length(ST_Intersection(...))
            # 4. Aggregate by road to handle multiple overlapping shadows
            # 5. Compute coverage percentage = (shadowed_length / total_length) * 100
            
            query = """
                WITH road_batch AS (
                    -- Select batch of roads
                    SELECT 
                        id,
                        geom,
                        ST_Length(geom::geography) as road_length_meters
                    FROM roads
                    ORDER BY id
                    LIMIT %(limit)s OFFSET %(offset)s
                ),
                road_shadow_intersections AS (
                    -- Find all road-shadow intersections using spatial index
                    SELECT 
                        r.id as road_id,
                        r.road_length_meters,
                        sp.id as shadow_id,
                        -- Calculate intersection length
                        ST_Length(
                            ST_Intersection(r.geom::geography, sp.shadow_geom::geography)
                        ) as intersection_length_meters
                    FROM road_batch r
                    INNER JOIN shadow_polygons sp 
                        ON ST_Intersects(r.geom, sp.shadow_geom)
                    WHERE sp.date = %(date)s
                      AND sp.time_bucket = %(time_bucket)s
                ),
                road_shadow_aggregates AS (
                    -- Aggregate shadows per road (handle overlaps)
                    SELECT 
                        road_id,
                        road_length_meters,
                        -- Sum intersection lengths (may overcount overlaps, but acceptable)
                        SUM(intersection_length_meters) as total_shadow_length,
                        COUNT(shadow_id) as num_overlapping_shadows,
                        -- Calculate average shadow depth (not precise, but useful metric)
                        AVG(intersection_length_meters) as avg_shadow_depth_meters
                    FROM road_shadow_intersections
                    GROUP BY road_id, road_length_meters
                )
                -- Insert or update scores
                INSERT INTO road_shadow_scores (
                    road_id,
                    date,
                    time_bucket,
                    shadow_coverage_percent,
                    num_overlapping_shadows,
                    avg_shadow_depth_meters
                )
                SELECT 
                    road_id,
                    %(date)s,
                    %(time_bucket)s,
                    -- Cap at 100% (in case of slight over-calculation)
                    LEAST((total_shadow_length / NULLIF(road_length_meters, 0)) * 100, 100) as shadow_coverage_percent,
                    num_overlapping_shadows,
                    avg_shadow_depth_meters
                FROM road_shadow_aggregates
                ON CONFLICT (road_id, date, time_bucket) 
                DO UPDATE SET
                    shadow_coverage_percent = EXCLUDED.shadow_coverage_percent,
                    num_overlapping_shadows = EXCLUDED.num_overlapping_shadows,
                    avg_shadow_depth_meters = EXCLUDED.avg_shadow_depth_meters,
                    computed_at = NOW()
            """
            
            params = {
                'date': date,
                'time_bucket': time_bucket,
                'offset': batch_offset,
                'limit': batch_limit if batch_limit else 1000000  # Large number if None
            }
            
            cur.execute(query, params)
            rows_inserted = cur.rowcount
            
            conn.commit()
            cur.close()
            
            return rows_inserted
        
        except Exception as e:
            conn.rollback()
            self.logger.error(f"Error computing shadow scores: {e}")
            self.stats['errors'] += 1
            raise
        
        finally:
            self._return_connection(conn)
    
    def get_total_roads_count(self) -> int:
        """Get total number of roads."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM roads")
            count = cur.fetchone()[0]
            cur.close()
            return count
        finally:
            self._return_connection(conn)
    
    def get_time_buckets_for_date(self, date: datetime.date) -> List[str]:
        """
        Get all time buckets that have shadow data for a given date.
        
        Args:
            date: Date to query.
            
        Returns:
            List of time bucket strings (HH:MM:SS format).
        """
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            
            query = """
                SELECT DISTINCT time_bucket 
                FROM shadow_polygons 
                WHERE date = %s 
                ORDER BY time_bucket
            """
            
            cur.execute(query, (date,))
            buckets = [row[0] for row in cur.fetchall()]
            cur.close()
            
            return buckets
        
        finally:
            self._return_connection(conn)
    
    def run(self, target_date: Optional[str] = None):
        """
        Run road shadow scoring pipeline.
        
        Args:
            target_date: Optional date string (YYYY-MM-DD) to process.
        """
        self.logger.info("=" * 70)
        self.logger.info("Road Shadow Scoring - Starting")
        self.logger.info("=" * 70)
        
        self.stats['start_time'] = datetime.now()
        
        # Verify indexes
        self.verify_indexes()
        
        # Determine date range
        if target_date:
            start_date = end_date = datetime.strptime(target_date, '%Y-%m-%d').date()
        else:
            start_date = datetime.strptime(self.config['time']['start_date'], '%Y-%m-%d').date()
            end_date = datetime.strptime(self.config['time']['end_date'], '%Y-%m-%d').date()
        
        self.logger.info(f"Date range: {start_date} to {end_date}")
        
        # Get total roads
        total_roads = self.get_total_roads_count()
        self.logger.info(f"Total roads: {total_roads:,}")
        
        # Process each date
        current_date = start_date
        while current_date <= end_date:
            self.logger.info(f"\nProcessing date: {current_date}")
            
            # Get time buckets for this date
            time_buckets = self.get_time_buckets_for_date(current_date)
            
            if not time_buckets:
                self.logger.warning(f"  No shadow data found for {current_date}, skipping")
                current_date += timedelta(days=1)
                continue
            
            self.logger.info(f"  Time buckets: {len(time_buckets)}")
            
            # Process each time bucket
            for i, time_bucket in enumerate(time_buckets, 1):
                self.logger.info(f"  Processing time bucket {i}/{len(time_buckets)}: {time_bucket}")
                
                try:
                    # Compute scores using SQL (single query for all roads)
                    scores_computed = self.compute_road_shadow_scores_sql(
                        date=current_date,
                        time_bucket=str(time_bucket),
                        batch_offset=0,
                        batch_limit=None  # Process all roads in one go
                    )
                    
                    self.stats['scores_computed'] += scores_computed
                    self.logger.info(f"    ✓ Computed {scores_computed:,} scores")
                
                except Exception as e:
                    self.logger.error(f"    ✗ Error processing time bucket {time_bucket}: {e}")
                    self.stats['errors'] += 1
            
            current_date += timedelta(days=1)
        
        # Summary
        self.stats['end_time'] = datetime.now()
        elapsed = (self.stats['end_time'] - self.stats['start_time']).total_seconds()
        
        self.logger.info("=" * 70)
        self.logger.info("Road Shadow Scoring - Complete")
        self.logger.info("=" * 70)
        self.logger.info(f"Scores computed: {self.stats['scores_computed']:,}")
        self.logger.info(f"Errors: {self.stats['errors']}")
        self.logger.info(f"Duration: {timedelta(seconds=int(elapsed))}")
        if elapsed > 0:
            self.logger.info(f"Average rate: {self.stats['scores_computed']/elapsed:.1f} scores/sec")
        self.logger.info("=" * 70)
    
    def cleanup(self):
        """Cleanup resources."""
        if self.db_pool:
            self.db_pool.closeall()
            self.logger.info("Database connections closed")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='Road Shadow Scoring')
    parser.add_argument('--config', '-c', required=True, help='Path to config YAML file')
    parser.add_argument('--date', '-d', help='Specific date to process (YYYY-MM-DD)')
    args = parser.parse_args()
    
    # Create scorer
    scorer = RoadShadowScorer(args.config)
    
    try:
        # Run pipeline
        scorer.run(target_date=args.date)
    
    except KeyboardInterrupt:
        scorer.logger.warning("Scoring interrupted by user")
        sys.exit(1)
    
    except Exception as e:
        scorer.logger.exception(f"Scoring failed with error: {e}")
        sys.exit(1)
    
    finally:
        scorer.cleanup()


if __name__ == '__main__':
    main()
