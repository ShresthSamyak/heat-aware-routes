#!/usr/bin/env python3
"""
Quick test to see if route calculation works end-to-end
"""
import requests
import json

print("🧪 Quick Route Test")
print("=" * 60)

# 1. Check Valhalla
print("\n1️⃣  Checking Valhalla...")
try:
    r = requests.get("http://localhost:8002/status", timeout=3)
    if r.status_code == 200:
        print("   ✅ Valhalla is running")
    else:
        print(f"   ⚠️  Valhalla returned status {r.status_code}")
except Exception as e:
    print(f"   ❌ Valhalla is NOT running: {e}")
    print("   Start with: Check if Valhalla service is running")

# 2. Check API
print("\n2️⃣  Checking API...")
try:
    r = requests.get("http://localhost:8000/health", timeout=3)
    data = r.json()
    print(f"   ✅ API is running")
    print(f"   - Valhalla connected: {data.get('valhalla_connected')}")
    print(f"   - Database connected: {data.get('database_connected')}")
except Exception as e:
    print(f"   ❌ API check failed: {e}")

# 3. Test route
print("\n3️⃣  Testing route calculation...")
try:
    request_data = {
        "start_lat": 12.9716,
        "start_lon": 77.5946,
        "end_lat": 12.9352,
        "end_lon": 77.6245,
        "departure_time": "2026-01-29T14:00:00+05:30",
        "preference": "coolest"
    }
    
    r = requests.post(
        "http://localhost:8000/route",
        json=request_data,
        timeout=30
    )
    
    if r.status_code == 200:
        data = r.json()
        print("   ✅ Route calculated successfully!")
        print(f"\n   Fastest route:")
        print(f"   - Distance: {data['fastest_metrics']['total_distance_meters']/1000:.2f} km")
        print(f"   - Duration: {data['fastest_metrics']['total_duration_seconds']/60:.1f} min")
        print(f"   - Shadow: {data['fastest_metrics']['average_shadow_coverage']:.1f}%")
        
        print(f"\n   Cool route:")
        print(f"   - Distance: {data['cool_metrics']['total_distance_meters']/1000:.2f} km")
        print(f"   - Duration: {data['cool_metrics']['total_duration_seconds']/60:.1f} min")
        print(f"   - Shadow: {data['cool_metrics']['average_shadow_coverage']:.1f}%")
        
        if data['fastest_metrics']['average_shadow_coverage'] == 45.0:
            print("\n   ⚠️  Shadow is still placeholder (45%)")
    else:
        error = r.json()
        print(f"   ❌ Route failed ({r.status_code})")
        print(f"   Error: {error.get('message', 'Unknown')}")
        
except Exception as e:
    print(f"   ❌ Route test failed: {e}")

print("\n" + "=" * 60)
print("Frontend should work if all checks passed ✓")
print("Open: http://localhost:5173")
