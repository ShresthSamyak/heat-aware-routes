#!/usr/bin/env python3
"""
Test script for shadow computation pipeline.

Tests the pipeline with a small dataset to verify:
- Database connection
- Building loading
- Shadow computation
- Data storage

Run with: python test_pipeline.py
"""

import sys
import logging
from datetime import datetime
import pytz

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('PipelineTest')

def test_configuration():
    """Test configuration loading."""
    logger.info("Testing configuration loading...")
    
    try:
        import yaml
        with open('config/shadow_pipeline.yaml', 'r') as f:
            config = yaml.safe_load(f)
        
        logger.info(f"✓ Configuration loaded")
        logger.info(f"  Database: {config['database']['name']}")
        logger.info(f"  Workers: {config['processing']['workers']}")
        logger.info(f"  Batch size: {config['processing']['batch_size']}")
        return True
    except Exception as e:
        logger.error(f"✗ Configuration loading failed: {e}")
        return False


def test_database_connection():
    """Test database connection."""
    logger.info("Testing database connection...")
    
    try:
        import psycopg2
        import os
        
        conn = psycopg2.connect(
            host='localhost',
            port=5432,
            database='coolroute_db',
            user='coolroute',
            password=os.environ.get('POSTGRES_PASSWORD', '')
        )
        
        cur = conn.cursor()
        cur.execute("SELECT version();")
        version = cur.fetchone()[0]
        logger.info(f"✓ Database connected: {version[:50]}...")
        
        # Check if tables exist
        cur.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = 'buildings'
            )
        """)
        buildings_exists = cur.fetchone()[0]
        
        cur.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = 'shadow_polygons'
            )
        """)
        shadows_exists = cur.fetchone()[0]
        
        logger.info(f"  buildings table: {'✓ exists' if buildings_exists else '✗ missing'}")
        logger.info(f"  shadow_polygons table: {'✓ exists' if shadows_exists else '✗ missing'}")
        
        cur.close()
        conn.close()
        
        return buildings_exists and shadows_exists
    
    except Exception as e:
        logger.error(f"✗ Database connection failed: {e}")
        return False


def test_modules():
    """Test required Python modules."""
    logger.info("Testing Python modules...")
    
    modules = {
        'sun': 'Sun position calculations',
        'shadow_engine': 'Shadow projection',
        'yaml': 'Configuration parsing',
        'psycopg2': 'PostgreSQL adapter',
        'shapely': 'Geometry operations',
        'pytz': 'Timezone support'
    }
    
    all_ok = True
    for module, description in modules.items():
        try:
            __import__(module)
            logger.info(f"  ✓ {module:15s} ({description})")
        except ImportError as e:
            logger.error(f"  ✗ {module:15s} - {e}")
            all_ok = False
    
    return all_ok


def test_shadow_calculation():
    """Test shadow calculation."""
    logger.info("Testing shadow calculation...")
    
    try:
        from shapely.geometry import Polygon
        from sun import get_sun_position
        from shadow_engine import calculate_shadow
        
        # Simple test building
        building = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
        
        # Test sun position
        ist = pytz.timezone('Asia/Kolkata')
        dt = datetime(2026, 1, 27, 14, 0, 0, tzinfo=ist)
        sun = get_sun_position(12.9716, 77.5946, dt)
        
        logger.info(f"  Sun position at 2 PM IST:")
        logger.info(f"    Azimuth: {sun['azimuth']:.2f}°")
        logger.info(f"    Elevation: {sun['elevation']:.2f}°")
        
        # Test shadow
        shadow = calculate_shadow(
            building,
            height_meters=20,
            azimuth=sun['azimuth'],
            elevation=sun['elevation']
        )
        
        logger.info(f"  Shadow calculation:")
        logger.info(f"    Building area: {building.area:.1f} m²")
        logger.info(f"    Shadow area: {shadow.area:.1f} m²")
        logger.info(f"  ✓ Shadow calculation successful")
        
        return True
    
    except Exception as e:
        logger.error(f"  ✗ Shadow calculation failed: {e}")
        return False


def test_time_buckets():
    """Test time bucket generation."""
    logger.info("Testing time bucket generation...")
    
    try:
        from datetime import time as dt_time, timedelta
        
        ist = pytz.timezone('Asia/Kolkata')
        date = datetime(2026, 1, 27).date()
        
        # Generate buckets
        start_hour = 6
        end_hour = 19
        interval = 15
        
        buckets = []
        current = datetime.combine(date, dt_time(start_hour, 0, 0))
        current = ist.localize(current)
        end = datetime.combine(date, dt_time(end_hour, 0, 0))
        end = ist.localize(end)
        
        while current <= end:
            buckets.append(current)
            current += timedelta(minutes=interval)
        
        logger.info(f"  Time buckets: {len(buckets)}")
        logger.info(f"    First: {buckets[0].strftime('%H:%M')}")
        logger.info(f"    Last: {buckets[-1].strftime('%H:%M')}")
        logger.info(f"  ✓ Time bucket generation successful")
        
        return True
    
    except Exception as e:
        logger.error(f"  ✗ Time bucket generation failed: {e}")
        return False


def main():
    """Run all tests."""
    logger.info("=" * 70)
    logger.info("Shadow Computation Pipeline - Test Suite")
    logger.info("=" * 70)
    
    tests = [
        ("Configuration", test_configuration),
        ("Python Modules", test_modules),
        ("Database Connection", test_database_connection),
        ("Shadow Calculation", test_shadow_calculation),
        ("Time Buckets", test_time_buckets),
    ]
    
    results = []
    for name, test_func in tests:
        logger.info("")
        passed = test_func()
        results.append((name, passed))
    
    # Summary
    logger.info("")
    logger.info("=" * 70)
    logger.info("Test Summary")
    logger.info("=" * 70)
    
    passed_count = sum(1 for _, passed in results if passed)
    total_count = len(results)
    
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        logger.info(f"{status:8s} {name}")
    
    logger.info("=" * 70)
    logger.info(f"Results: {passed_count}/{total_count} tests passed")
    logger.info("=" * 70)
    
    if passed_count == total_count:
        logger.info("✓ All tests passed! Pipeline is ready to run.")
        sys.exit(0)
    else:
        logger.error(f"✗ {total_count - passed_count} test(s) failed. Fix issues before running pipeline.")
        sys.exit(1)


if __name__ == '__main__':
    main()
