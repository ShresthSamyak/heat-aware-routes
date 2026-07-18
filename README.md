# 🗺️ CoolRoute: Heat-Aware & Shade-Optimized Routing Engine

CoolRoute is an advanced, production-grade geospatial routing engine and web application that calculates pedestrian navigation paths optimized for shade and heat mitigation. By combining astronomic solar calculations, 3D shadow projections, machine learning-based building height estimation, and OSM-based routing (Valhalla), CoolRoute dynamically determines the "coolest" (most shaded) paths versus the fastest paths for any given date and time.

---

## 🌟 Key Features

*   ☀️ **Dynamic Shadow Engine**: Calculates real-time 3D shadow projections for buildings based on solar azimuth and elevation at any given date, time, and timezone.
*   🤖 **ML-Based Height Predictor**: Predicts missing building heights in OpenStreetMap data using XGBoost/Random Forest models trained on building area, perimeter, and neighborhood density features.
*   🛤️ **Valhalla Routing Integration**: Interacts with the Valhalla routing engine, scoring road segments based on spatial intersection with computed shadow polygons.
*   ⚡ **High-Performance ETL Pipeline**: Multiprocessed shadow computation pipeline with batching, memory optimization, checkpoint/resume capabilities, and PostGIS spatial indexing.
*   🎨 **Interactive Modern Frontend**: Built with React, Vite, MapLibre GL JS, and Tailwind CSS, featuring interactive route comparison, real-time metrics, time-travel departure pickers, and multi-language support.

---

## 🏗️ System Architecture

The following diagram illustrates how the components of CoolRoute interact, from raw data ingest to frontend visualization:

```mermaid
graph TD
    A[OSM Data Ingest] --> B[PostGIS Database]
    B -->|Footprints & Heights| C[Shadow ETL Pipeline]
    
    %% ML Height Predictor
    B -->|Missing Heights| D[ML Height Predictor]
    D -->|Predicted Heights| B
    
    %% Shadow Engine
    C -->|Footprint + Height + Sun Position| E[Shadow Engine]
    E -->|Polygon Projections| B
    
    %% API
    B -->|Shadow Polygons| F[FastAPI Backend]
    G[Valhalla Router] <-->|Routing & Geometry| F
    
    %% User
    F -->|Fastest vs Coolest Routes| H[React Frontend]
    H -->|User Requests & Parameters| F
```

---

## 📁 Repository Structure

```
heat-aware-routes/
├── api/                       # FastAPI Server
│   ├── main.py                # API Gateway, routes, and endpoints
│   ├── models.py              # Pydantic schemas and database models
│   ├── valhalla_client.py     # Communication wrapper for Valhalla Router
│   └── test_api.py            # API Integration Tests
├── config/                    # Pipeline & Server configuration files
│   ├── demo.yaml              # Lightweight pipeline config for demo/testing
│   └── shadow_pipeline.yaml   # Production shadow computation config
├── frontend/                  # React Frontend Application
│   ├── src/
│   │   ├── components/        # MapView, RouteForm, RouteResults, LanguageToggle
│   │   ├── services/          # API Communication client
│   │   ├── locales/           # i18n Translation dictionaries
│   │   └── App.jsx            # Main app orchestrator
│   └── package.json           # Frontend package definitions
├── compute_shadows.py         # Parallelized shadow ETL pipeline orchestrator
├── shadow_engine.py           # Core geometry logic for building shadow casting
├── sun.py                     # Solar position calculator (Azimuth & Elevation)
├── height_predictor.py        # ML model code for building height estimation
├── train_height_model.py      # ML Model training script
├── road_shadow_scoring.py     # Algorithmic scoring of road network shadows
├── download_osm_pbf.py        # OSM data downloader
├── docker-compose.yml         # Container definitions for DB, Valhalla & API
└── API_TESTING.md             # In-depth testing commands and example responses
```

---

## 🛠️ Installation & Setup

### Prerequisites

*   **Python**: 3.10+
*   **Node.js**: 18+ (with npm)
*   **Docker & Docker Compose**: For PostgreSQL/PostGIS and Valhalla containers
*   **PostgreSQL / PostGIS**: Spatially enabled database instance

### 1. Database & Valhalla Setup

Clone the repository and spin up the database and routing container services using Docker Compose:

```bash
docker-compose up -d
```

This starts:
*   **PostgreSQL/PostGIS** on `localhost:5432`
*   **Valhalla Routing Engine** on `localhost:8002`

Configure the schema using:
```bash
python apply_shadow_schema.py
```

### 2. ETL & Shadow Generation Pipeline

To calculate building shadows, you first need building footprint geometries and heights. If heights are missing, train and run the ML Height Predictor:

```bash
# 1. Train the ML model using available OSM building heights
python train_height_model.py --train

# 2. Predict missing building heights
python height_predictor.py --predict

# 3. Run the shadow computation pipeline
python compute_shadows.py --config config/shadow_pipeline.yaml
```

To resume the pipeline from a checkpoint in case of interruption:
```bash
python compute_shadows.py --config config/shadow_pipeline.yaml --resume
```

### 3. API Server Setup

Install python dependencies for the API service:

```bash
pip install -r requirements_api.txt
```

Set up your `.env` configuration:
```bash
cp .env.example .env
# Edit .env with your local credentials and API configurations
```

Start the FastAPI application:
```bash
uvicorn api.main:app --reload --port 8000
```
The API documentation will be interactive and accessible at: [http://localhost:8000/docs](http://localhost:8000/docs).

### 4. Frontend Setup

Navigate to the `frontend/` directory, install packages, and spin up the Vite development server:

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your web browser.

---

## 🧮 Math & Core Logic

### 1. Solar Position (`sun.py`)
Calculates the exact position of the sun in the sky relative to a local coordinate system.
*   **Declination ($\delta$)**: Angular distance of the sun north or south of the celestial equator.
*   **Solar Hour Angle ($H$)**: Angular displacement of the sun east or west of the local meridian.
*   **Elevation ($\alpha$)**: $sin(\alpha) = sin(\phi)sin(\delta) + cos(\phi)cos(\delta)cos(H)$
*   **Azimuth ($\theta$)**: $cos(\theta) = \frac{sin(\delta) - sin(\alpha)sin(\phi)}{cos(\alpha)cos(\phi)}$

### 2. Shadow Projection (`shadow_engine.py`)
Projects the building's footprint polygon onto the ground in the opposite direction of the sun:
*   Given building height $h$, solar elevation angle $\alpha$, and solar azimuth angle $\theta$:
    *   **Shadow Length**: $L = \frac{h}{\tan(\alpha)}$
    *   **Offset Vector**: $dx = -L \cdot \sin(\theta)$, $dy = -L \cdot \cos(\theta)$
*   The shadow polygon is constructed as the convex hull of the original footprint polygon and its translated copy by $(dx, dy)$.

---

## 📡 API Reference

### Calculate Route
*   **Endpoint**: `POST /route`
*   **Headers**: `Content-Type: application/json`
*   **Request Body**:
```json
{
  "start_lat": 12.9716,
  "start_lon": 77.5946,
  "end_lat": 12.9352,
  "end_lon": 77.6245,
  "departure_time": "2026-07-19T14:00:00+05:30",
  "preference": "coolest"
}
```
*   **Response Body**:
```json
{
  "fastest_route": {
    "type": "Feature",
    "geometry": { "type": "LineString", "coordinates": [...] },
    "properties": { "time_seconds": 640, "distance_meters": 4320 }
  },
  "cool_route": {
    "type": "Feature",
    "geometry": { "type": "LineString", "coordinates": [...] },
    "properties": { "time_seconds": 780, "distance_meters": 4580 }
  },
  "shade_percentage": 76.4,
  "extra_time_minutes": 2.33,
  "recommendation": "The Coolest route offers 76% shade for an extra 2.3 minutes."
}
```

---

## 🧪 Running Tests

To verify that the computational engines and API connections work correctly, run the test suites:

```bash
# Test solar calculations
python -m unittest test_sun.py

# Test geometric shadow castings
python -m unittest test_shadow_engine.py

# Test API endpoints
pytest api/test_api.py
```

---

## 📜 License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
