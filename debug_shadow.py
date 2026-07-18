"""
Debug Shadow Computation - Minimal Test
"""
import psycopg2
from datetime import datetime
import pytz
from sun import get_sun_position
from shadow_engine import calculate_shadow
from shapely import wkb

print("=" * 60)
print("Shadow Computation Debug")
print("=" * 60)

# Step 1: Connect to database
print("\n[1] Connecting to database...")
conn = psycopg2.connect(
    host="localhost",
    port=5432,
    database="coolroute_db",
    user="coolroute",
    password="coolroute_password"
)
cur = conn.cursor()
print("    OK - Connected")

# Step 2: Get ONE building
print("\n[2] Loading test building...")
cur.execute("SELECT id, geom, height_meters FROM buildings WHERE height_meters > 0 LIMIT 1")
row = cur.fetchone()
building_id, geom_wkb, height = row
print(f"    OK - Building {building_id}, height={height}m")

# Step 3: Convert geometry
print("\n[3] Converting geometry...")
# PostGIS returns memoryview, need to convert properly
if isinstance(geom_wkb, memoryview):
    footprint = wkb.loads(geom_wkb.tobytes())
else:
    footprint = wkb.loads(geom_wkb)
print(f"    OK - Polygon with {len(footprint.exterior.coords)} points")
print(f"    Area: {footprint.area:.8f} degrees^2")

# Step 4: Get sun position
print("\n[4] Calculating sun position...")
tz = pytz.timezone('Asia/Kolkata')
dt = tz.localize(datetime(2026, 1, 29, 12, 0, 0))  # Noon
sun = get_sun_position(12.9355, 77.6245, dt)
print(f"    OK - Time: {dt}")
print(f"    Sun elevation: {sun['elevation']:.1f} degrees")
print(f"    Sun azimuth: {sun['azimuth']:.1f} degrees")

# Step 5: Calculate shadow
print("\n[5] Computing shadow...")
try:
    shadow = calculate_shadow(
        footprint,
        height,
        sun['azimuth'],
        sun['elevation'],
        validate=False
    )
    print(f"    OK - Shadow computed")
    print(f"    Shadow type: {shadow.geom_type}")
    print(f"    Shadow is empty: {shadow.is_empty}")
    if not shadow.is_empty:
        print(f"    Shadow area: {shadow.area:.8f} degrees^2")
        print(f"    Shadow WKT (first 100 chars): {shadow.wkt[:100]}...")
    else:
        print("    WARNING: Shadow is empty!")
except Exception as e:
    print(f"    ERROR: {e}")
    import traceback
    traceback.print_exc()
    shadow = None

# Step 6: Insert into database
if shadow and not shadow.is_empty:
    print("\n[6] Inserting shadow into database...")
    try:
        cur.execute("""
            INSERT INTO shadow_polygons 
            (building_id, shadow_geom, date, time_bucket, azimuth, elevation)
            VALUES (%s, ST_SetSRID(ST_GeomFromText(%s), 4326), %s, %s, %s, %s)
        """, (
            building_id,
            shadow.wkt,
            dt.date(),
            dt.time(),
            sun['azimuth'],
            sun['elevation']
        ))
        conn.commit()
        print("    OK - Shadow inserted")
        
        # Verify
        cur.execute("SELECT COUNT(*) FROM shadow_polygons WHERE building_id = %s", (building_id,))
        count = cur.fetchone()[0]
        print(f"    Verification: {count} shadow(s) for building {building_id}")
        
    except Exception as e:
        print(f"    ERROR during insert: {e}")
        import traceback
        traceback.print_exc()
        conn.rollback()

print("\n" + "=" * 60)
print("Debug Complete")
print("=" * 60)

cur.close()
conn.close()
