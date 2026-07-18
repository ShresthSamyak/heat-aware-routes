"""
Fill missing building heights using intelligent defaults.
Uses building levels when available, otherwise uses type-based defaults.
"""
import psycopg2

def main():
    print("=" * 60)
    print("Filling missing building heights...")
    print("=" * 60)
    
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
        return 1
    
    # Check how many buildings need heights
    cur.execute("SELECT COUNT(*) FROM buildings WHERE height_meters IS NULL")
    missing = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM buildings")
    total = cur.fetchone()[0]
    
    print(f"📊 Total buildings: {total}")
    print(f"⚠️  Missing heights: {missing}")
    print()
    
    if missing == 0:
        print("✅ All buildings already have heights!")
        cur.close()
        conn.close()
        return 0
    
    print("Filling heights using smart defaults...")
    print ()
    
    # 1. Fill from levels (3m per floor)
    cur.execute("""
        UPDATE buildings 
        SET height_meters = levels * 3.0 
        WHERE height_meters IS NULL AND levels IS NOT NULL
    """)
    count = cur.rowcount
    if count > 0:
        print(f"✅ Filled {count} heights from building levels (3m/floor)")
    
    # 2. Fill by building type
    height_by_type = {
        'residential': 9.0,
        'house': 6.0,
        'apartments': 24.0,
        'commercial': 12.0,
        'retail': 6.0,
        'office': 15.0,
        'industrial': 8.0,
        'school': 6.0,
        'university': 12.0,
        'hospital': 15.0,
        'yes': 10.0
    }
    
    for btype, height in height_by_type.items():
        cur.execute(f"""
            UPDATE buildings 
            SET height_meters = {height}
            WHERE height_meters IS NULL AND building_type = '{btype}'
        """)
        count = cur.rowcount
        if count > 0:
            print(f"✅ Filled {count} '{btype}' buildings with {height}m")
    
    # 3. Fill any remaining with generic height
    cur.execute("""
        UPDATE buildings 
        SET height_meters = 10.0 
        WHERE height_meters IS NULL
    """)
    count = cur.rowcount
    if count > 0:
        print(f"✅ Filled {count} remaining buildings with default 10m")
    
    conn.commit()
    
    # Show final statistics
    print()
    print("=" * 60)
    print("📊 Building Height Statistics:")
    print("=" * 60)
    
    cur.execute("""
        SELECT 
            COUNT(*) as count,
            ROUND(AVG(height_meters)::numeric, 1) as avg,
            ROUND(MIN(height_meters)::numeric, 1) as min_h,
            ROUND(MAX(height_meters)::numeric, 1) as max_h
        FROM buildings
    """)
    count, avg, min_h, max_h = cur.fetchone()
    
    print(f"   Total buildings: {count}")
    print(f"   Average height: {avg}m")
    print(f"   Range: {min_h}m - {max_h}m")
    
    # Show distribution by height range
    print()
    print("Height distribution:")
    cur.execute("""
        SELECT 
            CASE 
                WHEN height_meters < 6 THEN '< 6m (1-2 floors)'
                WHEN height_meters < 12 THEN '6-12m (2-4 floors)'
                WHEN height_meters < 18 THEN '12-18m (4-6 floors)'
                WHEN height_meters < 30 THEN '18-30m (6-10 floors)'
                ELSE '> 30m (10+ floors)'
            END as range,
            COUNT(*) as count
        FROM buildings
        GROUP BY range
        ORDER BY MIN(height_meters)
    """)
    
    for range_label, count in cur.fetchall():
        print(f"   {range_label}: {count} buildings")
    
    print()
    print("=" * 60)
    print("✅ All buildings now have height data!")
    print("=" * 60)
    print()
    print("Next step: Create config file and run shadow computation")
    print("  mkdir config")
    print("  (Create config/demo.yaml - see progress document)")
    print("  python compute_shadows.py --config config/demo.yaml --date 2026-01-28")
    
    cur.close()
    conn.close()
    
    return 0

if __name__ == "__main__":
    exit(main())
