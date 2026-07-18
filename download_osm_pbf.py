"""
Download OSM PBF data for Valhalla
Uses BBBike extract service to get a small PBF file for our test area
"""
import requests
import os

def download_osm_pbf():
    """Download OSM PBF file for Koramangala area"""
    
    print("=" * 70)
    print("Downloading OSM PBF Data for Valhalla")
    print("=" * 70)
    
    # For a quick demo, we'll use a very small extract
    # BBBike allows custom extracts, or we can use a pre-made one
    
    # Option 1: Download Bangalore extract from Geofabrik (larger, ~50MB)
    # geofabrik_url = "https://download.geofabrik.de/asia/india/karnataka-latest.osm.pbf"
    
    # Option 2: Use a smaller custom extract (recommended for demo)
    # We'll create a minimal PBF using osmium or use our existing data
    
    print("\nFor Valhalla demo, we need OSM data in PBF format.")
    print("Options:")
    print("1. Download full Bangalore area (~50MB) - most reliable")
    print("2. Convert our existing OSM XML to PBF - faster but requires tool")
    print("3. Use pre-built tiles (if available)")
    
    print("\nLet's try downloading a small Bangalore extract...")
    
    # Using a smaller extract source
    # Alternative: download from BBBike custom extract
    url = "https://download.bbbike.org/osm/bbbike/Bangalore/Bangalore.osm.pbf"
    
    output_file = "data/bangalore.osm.pbf"
    
    print(f"\nDownloading from: {url}")
    print("This may take 1-2 minutes...")
    
    try:
        response = requests.get(url, stream=True, timeout=300)
        
        if response.status_code == 200:
            total_size = int(response.headers.get('content-length', 0))
            
            with open(output_file, 'wb') as f:
                downloaded = 0
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total_size > 0:
                            percent = (downloaded / total_size) * 100
                            print(f"\rProgress: {percent:.1f}%", end='', flush=True)
            
            print(f"\n✅ Downloaded successfully!")
            print(f"   File: {output_file}")
            print(f"   Size: {os.path.getsize(output_file) / 1024 / 1024:.1f} MB")
            
            return True
            
        else:
            print(f"❌ Error: HTTP {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Download failed: {e}")
        print("\nAlternative: Using Geofabrik Karnataka extract...")
        
        # Fallback to Karnataka extract
        try:
            url = "https://download.geofabrik.de/asia/india/karnataka-latest.osm.pbf"
            print(f"Downloading from: {url}")
            print("This is larger (~50MB) and may take 3-5 minutes...")
            
            response = requests.get(url, stream=True, timeout=600)
            
            if response.status_code == 200:
                total_size = int(response.headers.get('content-length', 0))
                
                with open(output_file, 'wb') as f:
                    downloaded = 0
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total_size > 0:
                                percent = (downloaded / total_size) * 100
                                print(f"\rProgress: {percent:.1f}%", end='', flush=True)
                
                print(f"\n✅ Downloaded successfully!")
                print(f"   File: {output_file}")
                print(f"   Size: {os.path.getsize(output_file) / 1024 / 1024:.1f} MB")
                
                return True
            else:
                print(f"❌ Error: HTTP {response.status_code}")
                return False
                
        except Exception as e2:
            print(f"❌ Fallback also failed: {e2}")
            return False

if __name__ == "__main__":
    os.makedirs('data', exist_ok=True)
    
    success = download_osm_pbf()
    
    if success:
        print("\n" + "=" * 70)
        print("✅ OSM PBF Data Ready!")
        print("=" * 70)
        print("\nNext: Configure Valhalla to use this PBF file")
    else:
        print("\n" + "=" * 70)
        print("❌ Download Failed")
        print("=" * 70)
        print("\nYou may need to manually download OSM PBF data")
