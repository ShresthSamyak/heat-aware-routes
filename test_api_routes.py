#!/usr/bin/env python3
"""
Test the CoolRoute API - health check and route calculation
"""
import requests
import json
import sys

API_BASE = "http://localhost:8000"

def test_health():
    """Test health endpoint."""
    print("=" * 70)
    print("Testing /health endpoint")
    print("=" * 70)
    
    try:
        response = requests.get(f"{API_BASE}/health", timeout=5)
        response.raise_for_status()
        
        data = response.json()
        print(f"✅ Health check successful")
        print(f"   Status: {data.get('status')}")
        print(f"   Valhalla: {'✅ Connected' if data.get('valhalla_connected') else '❌ Disconnected'}")
        print(f"   Database: {'✅ Connected' if data.get('database_connected') else '❌ Disconnected'}")
        print()
        return True
        
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to API - is it running?")
        print("   Start with: python -m uvicorn api.main:app --reload --port 8000")
        return False
    except Exception as e:
        print(f"❌ Health check failed: {e}")
        return False


def test_route():
    """Test route calculation endpoint."""
    print("=" * 70)
    print("Testing /route endpoint")
    print("=" * 70)
    
    # Load test request
    try:
        with open('test_route_request.json', 'r') as f:
            request_data = json.load(f)
        
        print(f"📍 Route request:")
        print(f"   Start: {request_data['start_lat']}, {request_data['start_lon']}")
        print(f"   End: {request_data['end_lat']}, {request_data['end_lon']}")
        print(f"   Time: {request_data['departure_time']}")
        print()
        
    except FileNotFoundError:
        print("❌ test_route_request.json not found")
        return False
    
    # Make request
    try:
        print("⏳ Calculating route...")
        response = requests.post(
            f"{API_BASE}/route",
            json=request_data,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"   Response status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            
            print("✅ Route calculation successful!")
            print()
            print("📊 Results:")
            print()
            
            # Fastest route
            fastest = data.get('fastest_metrics', {})
            print("   🚗 Fastest Route:")
            print(f"      Distance: {fastest.get('total_distance_meters', 0)/1000:.2f} km")
            print(f"      Duration: {fastest.get('total_duration_seconds', 0)/60:.1f} min")
            print(f"      Shadow coverage: {fastest.get('average_shadow_coverage', 0):.1f}%")
            print()
            
            # Cool route
            cool = data.get('cool_metrics', {})
            print("   🌳 Cool Route:")
            print(f"      Distance: {cool.get('total_distance_meters', 0)/1000:.2f} km")
            print(f"      Duration: {cool.get('total_duration_seconds', 0)/60:.1f} min")
            print(f"      Shadow coverage: {cool.get('average_shadow_coverage', 0):.1f}%")
            print()
            
            # Comparison
            print("   📈 Comparison:")
            print(f"      Extra time: {data.get('extra_time_minutes', 0):.1f} min")
            print(f"      Extra distance: {data.get('extra_distance_meters', 0):.0f} m")
            print(f"      Shade percentage: {data.get('shade_percentage', 0):.1f}%")
            print()
            print(f"   💡 Recommendation: {data.get('recommendation', 'N/A')}")
            print()
            
            # Check if shadow is still placeholder
            if fastest.get('average_shadow_coverage') == 45.0 and cool.get('average_shadow_coverage') == 45.0:
                print("⚠️  NOTE: Shadow coverage is still using placeholder (45%)")
                print("   This will be replaced with real calculations")
            
            # Check geometry
            fastest_geom = data.get('fastest_route', {}).get('geometry')
            cool_geom = data.get('cool_route', {}).get('geometry')
            
            if fastest_geom and cool_geom:
                fastest_coords = len(fastest_geom.get('coordinates', []))
                cool_coords = len(cool_geom.get('coordinates', []))
                print()
                print("   🗺️  Route geometries:")
                print(f"      Fastest: {fastest_coords} coordinates")
                print(f"      Cool: {cool_coords} coordinates")
            
            return True
            
        elif response.status_code == 503:
            print("❌ Service unavailable (503)")
            print(f"   Error: {response.json().get('message', 'Unknown error')}")
            print()
            print("   This usually means Valhalla is not running")
            print("   Start with: docker-compose up -d valhalla")
            return False
            
        else:
            print(f"❌ Request failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"   Error: {error_data.get('message', 'Unknown error')}")
            except:
                print(f"   Response: {response.text[:200]}")
            return False
            
    except requests.exceptions.Timeout:
        print("❌ Request timed out (>30s)")
        print("   Valhalla may be starting up or overloaded")
        return False
        
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to API")
        return False
        
    except Exception as e:
        print(f"❌ Route calculation failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests."""
    print()
    print("🧪 CoolRoute API Test Suite")
    print()
    
    results = []
    
    # Test health
    health_ok = test_health()
    results.append(("Health Check", health_ok))
    
    if not health_ok:
        print()
        print("=" * 70)
        print("⚠️  Skipping route test - API not healthy")
        print("=" * 70)
    else:
        # Test route
        route_ok = test_route()
        results.append(("Route Calculation", route_ok))
    
    # Summary
    print()
    print("=" * 70)
    print("📋 Test Summary")
    print("=" * 70)
    
    for test_name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status:12s} {test_name}")
    
    print("=" * 70)
    
    passed_count = sum(1 for _, p in results if p)
    total_count = len(results)
    
    if passed_count == total_count:
        print(f"✅ All {total_count} tests passed!")
        return 0
    else:
        print(f"❌ {total_count - passed_count}/{total_count} tests failed")
        return 1


if __name__ == '__main__':
    sys.exit(main())
