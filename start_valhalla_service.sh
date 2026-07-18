#!/bin/bash
# Start Valhalla HTTP service natively

cd /home/wsl/valhalla_data

echo "🚀 Starting Valhalla HTTP Service on port 8002..."
echo "   Config: /home/wsl/valhalla_data/valhalla.json"
echo ""

# Run valhalla_service directly - it's a native HTTP server
/home/wsl/valhalla/build/valhalla_service /home/wsl/valhalla_data/valhalla.json 1
