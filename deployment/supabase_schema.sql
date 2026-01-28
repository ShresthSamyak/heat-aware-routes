-- CoolRoute Database Schema for Supabase
-- Run this after creating your Supabase project

-- Enable PostGIS extension
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;

-- Create tables (from your existing schema)
-- Buildings table
CREATE TABLE IF NOT EXISTS buildings (
    id BIGSERIAL PRIMARY KEY,
    osm_id BIGINT UNIQUE,
    building_type VARCHAR(50),
    height_meters DECIMAL(6,2),
    levels INTEGER,
    geom GEOMETRY(Polygon, 4326) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Spatial index on buildings
CREATE INDEX IF NOT EXISTS idx_buildings_geom ON buildings USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_buildings_type ON buildings (building_type);

-- Roads table
CREATE TABLE IF NOT EXISTS roads (
    id BIGSERIAL PRIMARY KEY,
    osm_id BIGINT,
    road_type VARCHAR(50),
    name VARCHAR(255),
    geom GEOMETRY(LineString, 4326) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_roads_geom ON roads USING GIST (geom);

-- Shadow polygons table (partitioned by date)
CREATE TABLE IF NOT EXISTS shadow_polygons (
    id BIGSERIAL,
    building_id BIGINT REFERENCES buildings(id),
    date DATE NOT NULL,
    time_bucket TIME NOT NULL,
    shadow_geom GEOMETRY(Polygon, 4326) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (id, date)
) PARTITION BY RANGE (date);

-- Create partitions for current year (example for 2026)
CREATE TABLE IF NOT EXISTS shadow_polygons_2026_01 PARTITION OF shadow_polygons
    FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');

CREATE TABLE IF NOT EXISTS shadow_polygons_2026_02 PARTITION OF shadow_polygons
    FOR VALUES FROM ('2026-02-01') TO ('2026-03-01');

-- Add more partitions as needed...

-- Indexes on shadow polygons
CREATE INDEX IF NOT EXISTS idx_shadow_polygons_geom ON shadow_polygons USING GIST (shadow_geom);
CREATE INDEX IF NOT EXISTS idx_shadow_polygons_time ON shadow_polygons (date, time_bucket);
CREATE INDEX IF NOT EXISTS idx_shadow_polygons_building ON shadow_polygons (building_id);

-- Road shadow scores table
CREATE TABLE IF NOT EXISTS road_shadow_scores (
    id BIGSERIAL PRIMARY KEY,
    road_id BIGINT REFERENCES roads(id),
    date DATE NOT NULL,
    time_bucket TIME NOT NULL,
    shadow_coverage_percent DECIMAL(5,2) NOT NULL,
    num_overlapping_shadows INTEGER,
    avg_shadow_depth_meters DECIMAL(8,2),
    computed_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(road_id, date, time_bucket)
);

CREATE INDEX IF NOT EXISTS idx_road_shadow_scores_road ON road_shadow_scores (road_id);
CREATE INDEX IF NOT EXISTS idx_road_shadow_scores_time ON road_shadow_scores (date, time_bucket);

-- ML predictions table
CREATE TABLE IF NOT EXISTS building_heights_ml (
    id BIGSERIAL PRIMARY KEY,
    building_id BIGINT REFERENCES buildings(id),
    predicted_height_meters DECIMAL(6,2) NOT NULL,
    confidence_score DECIMAL(5,4) NOT NULL,
    model_version VARCHAR(50) NOT NULL,
    feature_vector JSONB,
    predicted_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(building_id, model_version)
);

CREATE INDEX IF NOT EXISTS idx_building_heights_ml_building ON building_heights_ml (building_id);

-- Create read-only user for API (optional but recommended)
CREATE USER coolroute_api WITH PASSWORD 'change_this_password';
GRANT CONNECT ON DATABASE postgres TO coolroute_api;
GRANT USAGE ON SCHEMA public TO coolroute_api;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO coolroute_api;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO coolroute_api;

-- Create read-write user for data pipeline
CREATE USER coolroute_pipeline WITH PASSWORD 'change_this_password';
GRANT CONNECT ON DATABASE postgres TO coolroute_pipeline;
GRANT USAGE ON SCHEMA public TO coolroute_pipeline;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO coolroute_pipeline;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO coolroute_pipeline;

-- Row Level Security (optional for Supabase)
ALTER TABLE buildings ENABLE ROW LEVEL SECURITY;
ALTER TABLE roads ENABLE ROW LEVEL SECURITY;
ALTER TABLE shadow_polygons ENABLE ROW LEVEL SECURITY;
ALTER TABLE road_shadow_scores ENABLE ROW LEVEL SECURITY;

-- Allow public read access
CREATE POLICY "Allow public read on buildings" ON buildings FOR SELECT USING (true);
CREATE POLICY "Allow public read on roads" ON roads FOR SELECT USING (true);
CREATE POLICY "Allow public read on shadow_polygons" ON shadow_polygons FOR SELECT USING (true);
CREATE POLICY "Allow public read on road_shadow_scores" ON road_shadow_scores FOR SELECT USING (true);

-- Comments for documentation
COMMENT ON TABLE buildings IS 'Building footprints with height data from OSM';
COMMENT ON TABLE roads IS 'Road network from OpenStreetMap';
COMMENT ON TABLE shadow_polygons IS 'Pre-computed shadow polygons for each building at 15-min intervals';
COMMENT ON TABLE road_shadow_scores IS 'Shadow coverage scores for road segments';
COMMENT ON TABLE building_heights_ml IS 'ML-predicted building heights for buildings without OSM data';
