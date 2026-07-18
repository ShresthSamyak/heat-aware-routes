#!/usr/bin/env python3
import http.server
import socketserver
import json
import subprocess
import os

PORT = 8002

class ValhallaHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path == '/route':
            try:
                content_length = int(self.headers['Content-Length'])
                post_data = self.rfile.read(content_length)
                json_str = post_data.decode('utf-8')
                
                print(f"📨 Route request: {json_str[:100]}...")
                
                # Run valhalla_run_route with stderr redirected to suppress logs
                result = subprocess.run(
                    ['/home/wsl/valhalla/build/valhalla_run_route', 
                     '-c', '/home/wsl/valhalla_data/valhalla.json',
                     '-j', json_str],
                    capture_output=True,
                    timeout=30
                )
                
                if result.returncode == 0:
                    # Parse ONLY the JSON from stdout (filter out log lines)
                    stdout_str = result.stdout.decode('utf-8')
                    
                    # Find the JSON: it starts with { and ends with }
                    # Filter out lines that start with timestamps or log levels
                    json_lines = []
                    in_json = False
                    brace_count = 0
                    
                    for line in stdout_str.split('\n'):
                        # Skip log lines
                        if line.startswith('2026/') or '[INFO]' in line or '[ERROR]' in line or '[WARN]' in line or '[NARRATIVE]' in line or '[STATISTICS]' in line:
                            continue
                        
                        # Collect JSON lines
                        for char in line:
                            if char == '{':
                                in_json = True
                                brace_count += 1
                            if in_json:
                                json_lines.append(char)
                            if char == '}':
                                brace_count -= 1
                                if brace_count == 0 and in_json:
                                    in_json = False
                    
                    json_response = ''.join(json_lines)
                    
                    if json_response:
                        print(f"✅ SUCCESS! Route JSON extracted ({len(json_response)} bytes)")
                        self.send_response(200)
                        self.send_header('Content-type', 'application/json')
                        self.send_header('Access-Control-Allow-Origin', '*')
                        self.end_headers()
                        self.wfile.write(json_response.encode('utf-8'))
                    else:
                        print(f"❌ No JSON found in output")
                        self.send_response(500)
                        self.send_header('Content-type', 'application/json')
                        self.send_header('Access-Control-Allow-Origin', '*')
                        self.end_headers()
                        self.wfile.write(json.dumps({"error": "No JSON in response"}).encode())
                else:
                    print(f"❌ Failed: {result.stderr.decode()[:300]}")
                    self.send_response(500)
                    self.send_header('Content-type', 'application/json')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    self.wfile.write(json.dumps({"error": result.stderr.decode()}).encode())
                    
            except Exception as e:
                print(f"💥 Exception: {e}")
                self.send_response(500)
                self.send_header('Content-type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode())
        else:
            self.send_response(404)
            self.end_headers()
    
    def do_GET(self):
        if self.path == '/status':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(b'{"available_actions":["route"]}')
        else:
            self.send_response(404)
            self.end_headers()

print(f"🚀 Valhalla server on port {PORT} - READY (JSON-only mode)!")
with socketserver.TCPServer(("0.0.0.0", PORT), ValhallaHandler) as httpd:
    httpd.serve_forever()
