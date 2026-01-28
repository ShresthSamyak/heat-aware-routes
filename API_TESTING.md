# CoolRoute API - Test Commands

## Quick Test URLs

**Health Check:**
```bash
curl http://localhost:8000/health
```

**API Root:**
```bash
curl http://localhost:8000/
```

**Interactive Docs (Swagger UI):**
Open in browser: http://localhost:8000/docs

---

## Route Calculation

### Basic Route Request

```bash
curl -X POST http://localhost:8000/route \
  -H "Content-Type: application/json" \
  -d '{
    "start_lat": 12.9716,
    "start_lon": 77.5946,
    "end_lat": 12.9352,
    "end_lon": 77.6245,
    "departure_time": "2026-01-28T14:00:00+05:30",
    "preference": "coolest"
  }'
```

### Pretty Print Response

```bash
curl -X POST http://localhost:8000/route \
  -H "Content-Type: application/json" \
  -d '{
    "start_lat": 12.9716,
    "start_lon": 77.5946,
    "end_lat": 12.9352,
    "end_lon": 77.6245,
    "departure_time": "2026-01-28T14:00:00+05:30"
  }' | jq
```

### Different Locations

**Koramangala to MG Road:**
```bash
curl -X POST http://localhost:8000/route \
  -H "Content-Type: application/json" \
  -d '{
    "start_lat": 12.9352,
    "start_lon": 77.6245,
    "end_lat": 12.9758,
    "end_lon": 77.6060,
    "departure_time": "2026-01-28T15:30:00+05:30"
  }' | jq
```

---

## Using Postman

**Import Collection:**
1. Open Postman
2. Click "Import"
3. Select `CoolRoute_API.postman_collection.json`
4. All endpoints will be ready to test!

**Test Endpoints:**
- ✅ GET /health - Check if API is running
- ✅ GET / - Get API info
- ✅ POST /route - Calculate routes

---

## Expected Responses

### Health Check (200 OK)
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "valhalla_connected": false,
  "database_connected": false,
  "timestamp": "2026-01-28T07:15:00Z"
}
```

### Route Success (200 OK)
```json
{
  "fastest_route": {
    "type": "Feature",
    "geometry": {...},
    "properties": {...}
  },
  "cool_route": {
    "type": "Feature",
    "geometry": {...},
    "properties": {...}
  },
  "shade_percentage": 68.5,
  "extra_time_minutes": 2.17,
  "recommendation": "..."
}
```

### Validation Error (422)
```json
{
  "error": "ValidationError",
  "message": "Validation failed",
  "details": {...}
}
```

### Service Unavailable (503)
```json
{
  "error": "ServiceUnavailable",
  "message": "Valhalla routing service not available"
}
```

---

## Starting the API Server

```bash
# Navigate to project root
cd /home/shresth/Documents/heat-aware

# Set environment variables
export DB_HOST=localhost
export DB_PORT=5432
export DB_NAME=coolroute_db
export DB_USER=coolroute
export DB_PASSWORD=coolroute

# Start server
uvicorn api.main:app --reload --port 8000
```

Server will be running at: **http://localhost:8000**

Interactive docs at: **http://localhost:8000/docs**
