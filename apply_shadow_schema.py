#!/usr/bin/env python3
"""
Apply shadow tables schema to PostgreSQL database.
"""
import psycopg2
import sys
from pathlib import Path

def apply_schema():
    """Apply shadow_tables.sql to database."""
    
    # Read SQL file
    sql_file = Path(__file__).parent / 'schema.sql' / 'shadow_tables.sql'
    
    if not sql_file.exists():
        print(f"❌ SQL file not found: {sql_file}")
        return 1
    
    with open(sql_file, 'r', encoding='utf-8') as f:
        sql = f.read()
    
    print("=" * 70)
    print("Applying Shadow Tables Schema")
    print("=" * 70)
    print(f"📁 SQL file: {sql_file}")
    print()
    
    # Connect to database
    try:
        conn = psycopg2.connect(
            host='localhost',
            port=5432,
            database='coolroute_db',
            user='coolroute',
            password='coolroute_password'
        )
        
        print("✅ Connected to database: coolroute_db")
        print()
        
        # Execute SQL
        cur = conn.cursor()
        
        print("⚙️  Executing SQL...")
        cur.execute(sql)
        conn.commit()
        
        print("✅ Schema applied successfully!")
        print()
        
        # Verify tables exist
        print("Verifying tables...")
        cur.execute("""
            SELECT tablename, pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size
            FROM pg_tables 
            WHERE tablename IN ('shadow_polygons', 'road_shadow_scores')
            ORDER BY tablename
        """)
        
        tables = cur.fetchall()
        
        if tables:
            print(f"✅ Found {len(tables)} new table(s):")
            for table_name, size in tables:
                print(f"   📊 {table_name:25s} - {size}")
        else:
            print("⚠️  Warning: Tables not found (may not have been created)")
        
        print()
        
        # Verify indexes
        print("Verifying indexes...")
        cur.execute("""
            SELECT tablename, COUNT(*) as index_count
            FROM pg_indexes 
            WHERE tablename IN ('shadow_polygons', 'road_shadow_scores')
            GROUP BY tablename
            ORDER BY tablename
        """)
        
        indexes = cur.fetchall()
        
        if indexes:
            print(f"✅ Created indexes:")
            for table_name, count in indexes:
                print(f"   🔍 {table_name:25s} - {count} index(es)")
        
        print()
        
        # Check helper function
        print("Verifying helper function...")
        cur.execute("""
            SELECT EXISTS (
                SELECT 1 FROM pg_proc 
                WHERE proname = 'get_route_shadow_coverage'
            )
        """)
        
        func_exists = cur.fetchone()[0]
        
        if func_exists:
            print("✅ Helper function 'get_route_shadow_coverage' created")
        else:
            print("⚠️  Warning: Helper function not found")
        
        print()
        print("=" * 70)
        print("✅ Schema application complete!")
        print("=" * 70)
        print()
        print("Next step: Run shadow computation pipeline")
        print("  python compute_shadows.py")
        
        cur.close()
        conn.close()
        
        return 0
        
    except psycopg2.Error as e:
        print(f"❌ Database error: {e}")
        print()
        print("Make sure PostgreSQL is running:")
        print("  docker-compose up -d postgres")
        return 1
    
    except Exception as e:
        print(f"❌ Error: {e}")
        return 1


if __name__ == '__main__':
    sys.exit(apply_schema())
