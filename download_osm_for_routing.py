"""
Download OSM data for Valhalla routing
Downloads a small OSM extract for Koramangala area to build routing tiles
"""
import requests
import json
import time

def download_osm_for_routing():
    """Download OSM data using Overpass API"""
    
    print("=" * 70)
    print("Downloading OSM Data for Valhalla Routing")
    print("=" * 70)
    
    # Koramangala bounding box (same as before)
    bbox = {
        'south': 12.9340,
        'west': 77.6230,
        'north': 12.9370,
        'east': 77.6260
    }
    
    print(f"\nArea: Koramangala, Bangalore")
    print(f"Bounding Box: {bbox}")
    
    # Overpass query for routing data
    # Get all ways (roads, paths, etc.) for routing
    overpass_query = f"""
    [out:json][timeout:180];
    (
      way({bbox['south']},{bbox['west']},{bbox['north']},{bbox['east']})["highway"];
      way({bbox['south']},{bbox['west']},{bbox['north']},{bbox['east']})["route"];
      node(w);
    );
    out body;
    >;
    out skel qt;
    """
    
    overpass_url = "https://overpass-api.de/api/interpreter"
    
    print("\nQuerying Overpass API...")
    print("This may take 30-60 seconds...")
    
    try:
        response = requests.post(
            overpass_url,
            data={'data': overpass_query},
            timeout=180
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Count elements
            nodes = [e for e in data['elements'] if e['type'] == 'node']
            ways = [e for e in data['elements'] if e['type'] == 'way']
            
            print(f"\n✅ Downloaded successfully!")
            print(f"   Nodes: {len(nodes)}")
            print(f"   Ways: {len(ways)}")
            
            # Save to file
            output_file = "data/routing_data.json"
            with open(output_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            print(f"\n💾 Saved to: {output_file}")
            
            # Also create a minimal OSM XML for Valhalla
            # Valhalla needs OSM XML or PBF format
            create_osm_xml(data, "data/routing_data.osm")
            
            return True
            
        else:
            print(f"❌ Error: {response.status_code}")
            print(response.text[:500])
            return False
            
    except Exception as e:
        print(f"❌ Error downloading: {e}")
        return False

def create_osm_xml(json_data, output_file):
    """Convert JSON to OSM XML format for Valhalla"""
    print(f"\nConverting to OSM XML format...")
    
    # Simple OSM XML structure
    xml_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<osm version="0.6" generator="CoolRoute">',
    ]
    
    # Add nodes
    for element in json_data['elements']:
        if element['type'] == 'node':
            lat = element['lat']
            lon = element['lon']
            node_id = element['id']
            xml_lines.append(f'  <node id="{node_id}" lat="{lat}" lon="{lon}"/>')
    
    # Add ways
    for element in json_data['elements']:
        if element['type'] == 'way':
            way_id = element['id']
            xml_lines.append(f'  <way id="{way_id}">')
            
            # Add node references
            for nd in element.get('nodes', []):
                xml_lines.append(f'    <nd ref="{nd}"/>')
            
            # Add tags
            for key, value in element.get('tags', {}).items():
                # Escape XML special characters
                value = value.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')
                xml_lines.append(f'    <tag k="{key}" v="{value}"/>')
            
            xml_lines.append('  </way>')
    
    xml_lines.append('</osm>')
    
    # Write to file
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(xml_lines))
    
    print(f"✅ Created OSM XML: {output_file}")

if __name__ == "__main__":
    import os
    
    # Create data directory if needed
    os.makedirs('data', exist_ok=True)
    
    success = download_osm_for_routing()
    
    if success:
        print("\n" + "=" * 70)
        print("✅ OSM Data Ready for Valhalla!")
        print("=" * 70)
        print("\nNext step: Build Valhalla routing tiles")
    else:
        print("\n" + "=" * 70)
        print("❌ Download Failed")
        print("=" * 70)
