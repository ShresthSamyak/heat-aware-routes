"""
Download small Bangalore OSM extract for Valhalla
Uses BBBike extract service or finds smallest available Karnataka extract
"""
import requests
import os

def download_bangalore_extract():
    """Try multiple sources for small Bangalore extract"""
    
    print("=" * 70)
    print("Downloading Small Bangalore OSM Extract")
    print("=" * 70)
    
    # Option 1: Try BBBike Bangalore extract (smaller, ~20-50MB)
    sources = [
        {
            "name": "BBBike Bangalore PBF",
            "url": "http://download.bbbike.org/osm/bbbike/Bangalore/Bangalore.osm.pbf",
            "file": "bangalore_small.osm.pbf"
        },
        {
            "name": "BBBike Bangalore GZ",
            "url": "http://download.bbbike.org/osm/bbbike/Bangalore/Bangalore.osm.gz",
            "file": "bangalore_small.osm.gz"
        },
        {
            "name": "OpenStreetMap.fr Karnataka",
            "url": "https://download.openstreetmap.fr/extracts/asia/india/karnataka.osm.pbf",
            "file": "karnataka.osm.pbf"
        }
    ]
    
    for source in sources:
        print(f"\n📥 Trying: {source['name']}")
        print(f"   URL: {source['url']}")
        
        try:
            response = requests.get(source['url'], stream=True, timeout=60, allow_redirects=True)
            
            if response.status_code == 200:
                output_file = f"data/{source['file']}"
                total_size = int(response.headers.get('content-length', 0))
                
                print(f"   Downloading...")
                
                with open(output_file, 'wb') as f:
                    downloaded = 0
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total_size > 0:
                                percent = (downloaded / total_size) * 100
                                mb_down = downloaded / 1024 / 1024
                                mb_total = total_size / 1024 / 1024
                                print(f"\r   Progress: {percent:.1f}% ({mb_down:.1f}/{mb_total:.1f} MB)", end='', flush=True)
                
                file_size = os.path.getsize(output_file)
                print(f"\n   ✅ Downloaded successfully!")
                print(f"   File: {output_file}")
                print(f"   Size: {file_size / 1024 / 1024:.1f} MB")
                
                # Rename to standard name
                final_file = "data/bangalore_extract.osm.pbf"
                if output_file != final_file:
                    if source['file'].endswith('.gz'):
                        print(f"   Note: Downloaded .gz file, needs decompression")
                    else:
                        os.rename(output_file, final_file)
                        print(f"   Renamed to: {final_file}")
                
                return True
                
            else:
                print(f"   ❌ Failed: HTTP {response.status_code}")
                continue
                
        except Exception as e:
            print(f"   ❌ Error: {e}")
            continue
    
    print("\n❌ All download sources failed")
    print("\nManual download required:")
    print("1. Go to http://download.bbbike.org/osm/bbbike/Bangalore/")
    print("2. Download Bangalore.osm.pbf")
    print("3. Save to: data/bangalore_extract.osm.pbf")
    
    return False

if __name__ == "__main__":
    os.makedirs('data', exist_ok=True)
    
    success = download_bangalore_extract()
    
    if success:
        print("\n" + "=" * 70)
        print("✅ Bangalore Extract Ready!")
        print("=" * 70)
        print("\nNext: Build Valhalla tiles from this extract")
    else:
        print("\n" + "=" * 70)
        print("❌ Download Failed - Manual Download Needed")
        print("=" * 70)
