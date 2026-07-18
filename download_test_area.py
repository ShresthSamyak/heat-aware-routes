"""
Download OpenStreetMap data for a small test area in Bengaluru.
This script uses the Overpass API to fetch buildings and roads.
"""
import requests
import json
import os

def main():
    # Create data directory
    os.makedirs("data", exist_ok=True)
    
    print("=" * 60)
    print("Downloading OpenStreetMap data for test area...")
    print("=" * 60)
    print("Area: Koramangala, Bangalore (small sample ~500m x 500m)")
    print("This is about 4-5 blocks, perfect for demo")
    print()
    
    # Small bounding box - Koramangala area
    # Format: lat_min,lon_min,lat_max,lon_max
    bbox = "12.9340,77.6230,12.9370,77.6260"
    
    # Overpass query to get buildings and roads
    query = f"""
[out:json][timeout:60];
(
  way["building"]({bbox});
  way["highway"]({bbox});
);
out geom;
"""
    
    url = "https://overpass-api.de/api/interpreter"
    
    try:
        print("Querying Overpass API...")
        print("(This may take 10-30 seconds)")
        
        response = requests.post(url, data={"data": query}, timeout=120)
        response.raise_for_status()
        
        data = response.json()
        
        # Save to file
        output_file = "data/test_area.json"
        with open(output_file, "w") as f:
            json.dump(data, f, indent=2)
        
        # Count elements
        buildings = sum(1 for el in data['elements'] if 'building' in el.get('tags', {}))
        roads = sum(1 for el in data['elements'] if 'highway' in el.get('tags', {}))
        
        print()
        print("=" * 60)
        print("✅ Download successful!")
        print("=" * 60)
        print(f"📁 Saved to: {output_file}")
        print(f"🏢 Buildings: {buildings}")
        print(f"🛣️  Roads: {roads}")
        print(f"📊 Total elements: {len(data['elements'])}")
        print()
        print("Next step: Run 'python import_test_data.py'")
        
    except requests.exceptions.Timeout:
        print("❌ Request timed out. Try a smaller area or try again later.")
        return 1
    except requests.exceptions.RequestException as e:
        print(f"❌ Error downloading data: {e}")
        return 1
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())
