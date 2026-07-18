"""
Simple Shadow Computation - Demo Version
=========================================

Simplified shadow computation for demo purposes.
No multiprocessing, no checkpoints - just straightforward computation.

This computes shadows for all buildings for each hour from 6 AM to 6 PM.
"""
import psycopg2
from datetime import datetime, time, timedelta
import pytz
from sun import get_sun_position
from shadow_engine import calculate_shadow
from shapely import wkb

def main():
    print("=" * 70)
    print("Simple Shadow Computation - Demo")
    print("=" * 70)
    
    # Connect to database
    print("\n📡 Connecting to database...")
    try:
        conn = psycopg2.connect(
            host="localhost",
            port=5432,
            database="coolroute_db",
            user="coolroute",
            password="coolroute_password"
        )
        cur = conn.cursor()
        print("✅ Connected!")
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return 1
    
    # Get all buildings
    print("\n📊 Loading buildings...")
    cur.execute("SELECT id, geom, height_meters FROM buildings ORDER BY id")
    buildings = cur.fetchall()
    print(f"✅ Loaded {len(buildings)} buildings")
    
    # Configuration
    date = datetime(2026, 1, 29)
    tz = pytz.timezone('Asia/Kolkata')
    lat, lon = 12.9355, 77.6245
    min_elevation = 5  # Skip sun below 5 degrees
    
    print(f"\n⏰ Computing shadows for {date.date()}")
    print(f"📍 Location: {lat}°N, {lon}°E")
    print(f"🕐 Time range: 6:00 AM - 6:00 PM (hourly)")
    
    # Statistics
    shadows_computed = 0
    buildings_processed = 0
    errors = 0
    
    # For each hour from 6 AM to 6 PM
    total_hours = 13  # 6 AM to 6 PM inclusive
    for hour in range(6, 19):
        dt = tz.localize(datetime(2026, 1, 29, hour, 0, 0))
        
        # Get sun position
        sun = get_sun_position(lat, lon, dt)
        
        # Skip if sun too low
        if sun['elevation'] < min_elevation:
            print(f"\n  ⏭️  {hour:02d}:00 - Sun too low ({sun['elevation']:.1f}°), skipping")
            continue
        
        print(f"\n  🌞 {hour:02d}:00 - Sun at {sun['elevation']:.1f}° elevation, {sun['azimuth']:.1f}° azimuth")
        
        hour_shadows = 0
        
        # Compute shadow for each building
        for building_id, geom_wkb, height in buildings:
            try:
                # Convert WKB to Shapely polygon
                # PostGIS returns memoryview, convert properly
                if isinstance(geom_wkb, memoryview):
                    footprint = wkb.loads(geom_wkb.tobytes())
                else:
                    footprint = wkb.loads(geom_wkb)
                
                # Calculate shadow
                shadow = calculate_shadow(
                    footprint,
                    height,
                    sun['azimuth'],
                    sun['elevation'],
                    validate=False  # Skip validation for speed
                )
                
                # Skip empty shadows
                if shadow.is_empty or shadow.area == 0:
                    continue
                
                # Store shadow in database
                cur.execute("""
                    INSERT INTO shadow_polygons 
                    (building_id, shadow_geom, date, time_bucket, azimuth, elevation)
                    VALUES (%s, ST_SetSRID(ST_GeomFromText(%s), 4326), %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                """, (
                    building_id,
                    shadow.wkt,
                    date.date(),
                    dt.time(),
                    sun['azimuth'],
                    sun['elevation']
                ))
                
                hour_shadows += 1
                shadows_computed += 1
                
            except Exception as e:
                errors += 1
                if errors <= 5:  # Only show first 5 errors
                    print(f"     ⚠️  Error for building {building_id}: {e}")
        
        # Commit after each hour
        conn.commit()
        print(f"     ✅ Computed {hour_shadows} shadows for this hour")
        
        # Update buildings processed count (do this once)
        if hour == 6:
            buildings_processed = len(buildings)
    
    print("\n" + "=" * 70)
    print("✅ Shadow Computation Complete!")
    print("=" * 70)
    print(f"🏢 Buildings processed: {buildings_processed}")
    print(f"🌑 Total shadows computed: {shadows_computed}")
    print(f"⚠️  Errors: {errors}")
    
    # Show sample statistics
    print("\n📊 Shadow Statistics:")
    cur.execute("""
        SELECT 
            COUNT(DISTINCT building_id) as buildings_with_shadows,
            COUNT(*) as total_shadows,
            COUNT(DISTINCT time_bucket) as time_buckets
        FROM shadow_polygons
    """)
    result = cur.fetchone()
    print(f"   Buildings with shadows: {result[0]}")
    print(f"   Total shadow polygons: {result[1]}")
    print(f"   Time buckets covered: {result[2]}")
    
    # Sample shadow
    print("\n🔍 Sample shadow polygon:")
    cur.execute("""
        SELECT building_id, date, time_bucket, 
               ROUND(elevation::numeric, 1) as elevation,
               ROUND(azimuth::numeric, 1) as azimuth,
               ROUND(ST_Area(shadow_geom::geography)::numeric, 2) as area_m2
        FROM shadow_polygons
        LIMIT 1
    """)
    row = cur.fetchone()
    if row:
        print(f"   Building: {row[0]}")
        print(f"   Time: {row[1]} {row[2]}")
        print(f"   Sun: {row[3]}° elevation, {row[4]}° azimuth")
        print(f"   Shadow area: {row[5]} m²")
    
    print("\n" + "=" * 70)
    print("Next step: Run 'python road_shadow_scoring.py' (if you have that script)")
    print("Or test the data:")
    print("  docker exec -it coolroute-postgres psql -U coolroute -d coolroute_db")
    print("  SELECT * FROM shadow_polygons LIMIT 5;")
    print("=" * 70)
    
    cur.close()
    conn.close()
    
    return 0

if __name__ == "__main__":
    exit(main())
