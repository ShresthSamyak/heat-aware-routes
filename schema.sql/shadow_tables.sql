-- Shadow Computation Tables
-- ===========================
-- Tables for storing pre-computed shadow polygons and road shadow scores
-- Run this to add shadow capabilities to existing CoolRoute database

-- Enable PostGIS if not already enabled
CREATE EXTENSION IF NOT EXISTS postgis;

-- ============================================================================
-- Shadow Polygons Table
-- ============================================================================
-- Stores pre-computed shadow geometries for each building at each time bucket
-- For MVP: Single day (2026-01-29), 15-minute intervals from 6am-6pm (48 buckets)

CREATE TABLE IF NOT EXISTS shadow_polygons (
    id BIGSERIAL PRIMARY KEY,
    building_id BIGINT NOT NULL REFERENCES buildings(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    time_bucket TIME NOT NULL,
    shadow_geom GEOMETRY(Polygon, 4326) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    
    -- Ensure uniqueness per building+date+time
    UNIQUE(building_id, date, time_bucket)
);

-- Spatial index for efficient geometry queries
CREATE INDEX IF NOT EXISTS idx_shadow_polygons_geom 
    ON shadow_polygons USING GIST (shadow_geom);

-- Index for time-based lookups (most common query pattern)
CREATE INDEX IF NOT EXISTS idx_shadow_polygons_time 
    ON shadow_polygons (date, time_bucket);

-- Index for building lookups
CREATE INDEX IF NOT EXISTS idx_shadow_polygons_building 
    ON shadow_polygons (building_id);

-- Composite index for combined queries
CREATE INDEX IF NOT EXISTS idx_shadow_polygons_lookup
    ON shadow_polygons (date, time_bucket, building_id);

COMMENT ON TABLE shadow_polygons IS 
    'Pre-computed shadow polygons for buildings at 15-minute intervals. '
    'Shadow geometry is calculated based on building height, sun azimuth, and sun elevation.';

COMMENT ON COLUMN shadow_polygons.shadow_geom IS 
    'Polygon geometry representing the shadow cast by the building at this specific date/time';

COMMENT ON COLUMN shadow_polygons.time_bucket IS 
    'Time of day rounded to 15-minute intervals (e.g., 14:00:00, 14:15:00)';


-- ============================================================================
-- Road Shadow Scores Table
-- ============================================================================
-- Stores shadow coverage percentages for road segments
-- Computed by intersecting roads with shadow polygons

CREATE TABLE IF NOT EXISTS road_shadow_scores (
    id BIGSERIAL PRIMARY KEY,
    road_id BIGINT NOT NULL REFERENCES roads(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    time_bucket TIME NOT NULL,
    shadow_coverage_percent DECIMAL(5,2) NOT NULL CHECK (
        shadow_coverage_percent >= 0 AND shadow_coverage_percent <= 100
    ),
    shaded_length_meters DECIMAL(10,2),
    total_length_meters DECIMAL(10,2),
    num_overlapping_shadows INTEGER DEFAULT 0,
    computed_at TIMESTAMP DEFAULT NOW(),
    
    -- Ensure uniqueness per road+date+time
    UNIQUE(road_id, date, time_bucket)
);

-- Index for road-based lookups (main API query pattern)
CREATE INDEX IF NOT EXISTS idx_road_shadow_scores_road 
    ON road_shadow_scores (road_id);

-- Index for time-based lookups
CREATE INDEX IF NOT EXISTS idx_road_shadow_scores_time 
    ON road_shadow_scores (date, time_bucket);

-- Composite index for the most common API query:
-- "Get shadow scores for specific roads at specific time"
CREATE INDEX IF NOT EXISTS idx_road_shadow_scores_lookup
    ON road_shadow_scores (date, time_bucket, road_id);

COMMENT ON TABLE road_shadow_scores IS 
    'Shadow coverage percentages for road segments. '
    'Scores are computed by intersecting road geometries with shadow polygons.';

COMMENT ON COLUMN road_shadow_scores.shadow_coverage_percent IS 
    'Percentage of road segment covered by shadows (0-100). '
    'Calculated as: (shaded_length / total_length) * 100';

COMMENT ON COLUMN road_shadow_scores.shaded_length_meters IS 
    'Total length of road segment covered by shadows in meters';

COMMENT ON COLUMN road_shadow_scores.total_length_meters IS 
    'Total length of road segment in meters';

COMMENT ON COLUMN road_shadow_scores.num_overlapping_shadows IS 
    'Number of building shadows overlapping this road segment';


-- ============================================================================
-- Helper Functions
-- ============================================================================

-- Function to get shadow coverage for a route at a specific time
-- This will be used by the API
CREATE OR REPLACE FUNCTION get_route_shadow_coverage(
    route_wkt TEXT,
    query_date DATE,
    query_time TIME
) RETURNS DECIMAL(5,2) AS $$
DECLARE
    shadow_coverage DECIMAL(5,2);
BEGIN
    WITH route_line AS (
        SELECT ST_SetSRID(ST_GeomFromText(route_wkt), 4326) AS geom
    )
    SELECT 
        COALESCE(
            SUM(
                ST_Length(ST_Intersection(r.geom, rl.geom)::geography) * 
                rss.shadow_coverage_percent
            ) / NULLIF(ST_Length(rl.geom::geography), 0),
            0
        )::DECIMAL(5,2)
    INTO shadow_coverage
    FROM route_line rl
    JOIN roads r ON ST_Intersects(r.geom, rl.geom)
    LEFT JOIN road_shadow_scores rss ON (
        rss.road_id = r.id AND
        rss.date = query_date AND
        rss.time_bucket = query_time
    )
    WHERE ST_Length(ST_Intersection(r.geom, rl.geom)::geography) > 0.1;
    
    RETURN COALESCE(shadow_coverage, 0);
END;
$$ LANGUAGE plpgsql IMMUTABLE;

COMMENT ON FUNCTION get_route_shadow_coverage IS 
    'Calculate weighted average shadow coverage for a route geometry. '
    'Returns percentage (0-100) based on road segment shadow scores.';


-- ============================================================================
-- Grant Permissions
-- ============================================================================

-- Grant read access to API user (if exists)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'coolroute_api') THEN
        GRANT SELECT ON shadow_polygons TO coolroute_api;
        GRANT SELECT ON road_shadow_scores TO coolroute_api;
        GRANT EXECUTE ON FUNCTION get_route_shadow_coverage(TEXT, DATE, TIME) TO coolroute_api;
    END IF;
END $$;

-- Grant write access to pipeline user (if exists)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'coolroute_pipeline') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON shadow_polygons TO coolroute_pipeline;
        GRANT SELECT, INSERT, UPDATE, DELETE ON road_shadow_scores TO coolroute_pipeline;
        GRANT USAGE, SELECT ON SEQUENCE shadow_polygons_id_seq TO coolroute_pipeline;
        GRANT USAGE, SELECT ON SEQUENCE road_shadow_scores_id_seq TO coolroute_pipeline;
    END IF;
END $$;


-- ============================================================================
-- Validation Queries
-- ============================================================================

-- Uncomment these to validate the schema after creation:

-- -- Check if tables exist
-- SELECT 
--     tablename, 
--     pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size
-- FROM pg_tables 
-- WHERE tablename IN ('shadow_polygons', 'road_shadow_scores');

-- -- Check indexes
-- SELECT 
--     schemaname, tablename, indexname, indexdef 
-- FROM pg_indexes 
-- WHERE tablename IN ('shadow_polygons', 'road_shadow_scores')
-- ORDER BY tablename, indexname;

-- -- Test helper function
-- SELECT get_route_shadow_coverage(
--     'LINESTRING(77.5946 12.9716, 77.6245 12.9352)',
--     '2026-01-29',
--     '14:00:00'
-- ) AS shadow_coverage_percent;
