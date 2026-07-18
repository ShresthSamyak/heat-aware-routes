"""
Import downloaded OSM data into PostgreSQL/PostGIS database.
Processes buildings and roads from the test area.
"""
import json
import psycopg2
from shapely.geometry import Polygon, LineString

def main():
    print("=" * 60)
    print("Importing OSM data to PostgreSQL...")
    print("=" * 60)
    
    # Connect to database
    try:
        conn = psycopg2.connect(
            host="localhost",
            port=5432,
            database="coolroute_db",
            user="coolroute",
            password="coolroute_password"
        )
        cur = conn.cursor()
        print("✅ Connected to database")
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        print("Make sure PostgreSQL is running: docker-compose up -d postgres")
        return 1
    
    # Load OSM data
    try:
        print("Loading data file...")
        with open("data/test_area.json") as f:
            data = json.load(f)
        print(f"✅ Loaded {len(data['elements'])} elements")
    except FileNotFoundError:
        print("❌ File not found: data/test_area.json")
        print("Run 'python download_test_area.py' first!")
        return 1
    except Exception as e:
        print(f"❌ Error loading file: {e}")
        return 1
    
    print()
    print("Processing elements...")
    
    # Counters
    buildings_imported = 0
    roads_imported = 0
    errors = 0
    
    # Import buildings
    for element in data['elements']:
        tags = element.get('tags', {})
        
        if 'building' in tags:
            try:
                # Get coordinates
                geometry = element.get('geometry', [])
                if len(geometry) < 3:
                    continue
                
                coords = [(node['lon'], node['lat']) for node in geometry]
                
                # Ensure closed polygon
                if coords[0] != coords[-1]:
                    coords.append(coords[0])
                
                geom = Polygon(coords)
                
                # Skip invalid geometries
                if not geom.is_valid or geom.area == 0:
                    continue
                
                # Extract metadata
                height = tags.get('height')
                if height:
                    try:
                        # Remove 'm' or 'meters' suffix
                        height = float(str(height).replace('m', '').replace('meters', '').strip())
                    except:
                        height = None
                
                levels = tags.get('building:levels')
                if levels:
                    try:
                        levels = int(levels)
                    except:
                        levels = None
                
                building_type = tags.get('building', 'yes')
                
                # Insert into database
                cur.execute("""
                    INSERT INTO buildings (osm_id, geom, height_meters, levels, building_type)
                    VALUES (%s, ST_SetSRID(ST_GeomFromText(%s), 4326), %s, %s, %s)
                """, (element['id'], geom.wkt, height, levels, building_type))
                
                buildings_imported += 1
                
                # Progress indicator
                if buildings_imported % 10 == 0:
                    print(f"  Imported {buildings_imported} buildings...", end='\r')
                
            except Exception as e:
                errors += 1
                if errors <= 5:  # Show first 5 errors
                    print(f"\n  Warning: Error importing building {element['id']}: {e}")
    
    print(f"  Imported {buildings_imported} buildings... Done!")
    
    # Import roads
    for element in data['elements']:
        tags = element.get('tags', {})
        
        if 'highway' in tags:
            try:
                geometry = element.get('geometry', [])
                if len(geometry) < 2:
                    continue
                
                coords = [(node['lon'], node['lat']) for node in geometry]
                geom = LineString(coords)
                
                if not geom.is_valid or geom.length == 0:
                    continue
                
                name = tags.get('name', '')
                highway = tags.get('highway', '')
                
                cur.execute("""
                    INSERT INTO roads (osm_id, geom, name, highway)
                    VALUES (%s, ST_SetSRID(ST_GeomFromText(%s), 4326), %s, %s)
                """, (element['id'], geom.wkt, name, highway))
                
                roads_imported += 1
                
                if roads_imported % 10 == 0:
                    print(f"  Imported {roads_imported} roads...", end='\r')
                
            except Exception as e:
                errors += 1
                if errors <= 5:
                    print(f"\n  Warning: Error importing road {element['id']}: {e}")
    
    print(f"  Imported {roads_imported} roads... Done!         ")
    
    # Commit transaction
    conn.commit()
    
    print()
    print("=" * 60)
    print("✅ Import complete!")
    print("=" * 60)
    print(f"🏢 Buildings imported: {buildings_imported}")
    print(f"🛣️  Roads imported: {roads_imported}")
    if errors > 0:
        print(f"⚠️  Errors/skipped: {errors}")
    
    # Show sample data
    print()
    print("📊 Sample building:")
    cur.execute("SELECT id, building_type, height_meters, levels FROM buildings LIMIT 1")
    row = cur.fetchone()
    if row:
        print(f"   ID: {row[0]}, Type: {row[1]}, Height: {row[2]}m, Levels: {row[3]}")
    
    print()
    print("Next step: Run 'python fill_heights.py'")
    
    cur.close()
    conn.close()
    
    return 0

if __name__ == "__main__":
    exit(main())
