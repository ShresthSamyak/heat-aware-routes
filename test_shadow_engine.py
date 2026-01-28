"""
Unit Tests for Shadow Projection Engine
========================================

Comprehensive test suite for shadow_engine.py including geometry validation,
shadow calculations, edge cases, and batch processing.

Run with: pytest test_shadow_engine.py -v
"""

import pytest
import math
from shapely.geometry import Polygon, Point
from shadow_engine import (
    calculate_shadow,
    calculate_shadows_batch,
    merge_shadows,
    calculate_shadow_displacement,
    project_polygon_vertices,
    validate_building_polygon,
    validate_solar_angles,
    InvalidGeometryError,
    InvalidSolarAngleError,
    ShadowProjectionError
)


class TestValidation:
    """Test input validation functions."""
    
    def test_validate_building_polygon_valid(self):
        """Test validation accepts valid polygons."""
        polygon = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
        validate_building_polygon(polygon)  # Should not raise
    
    def test_validate_building_polygon_empty(self):
        """Test validation rejects empty polygons."""
        empty = Polygon()
        with pytest.raises(InvalidGeometryError, match="empty"):
            validate_building_polygon(empty)
    
    def test_validate_building_polygon_invalid_type(self):
        """Test validation rejects non-polygon types."""
        with pytest.raises(TypeError, match="Polygon"):
            validate_building_polygon("not a polygon")
        
        with pytest.raises(TypeError, match="Polygon"):
            validate_building_polygon([(0, 0), (10, 0), (10, 10)])
    
    def test_validate_building_polygon_zero_area(self):
        """Test validation rejects zero-area polygons."""
        # Line (degenerate polygon)
        line = Polygon([(0, 0), (10, 0), (10, 0), (0, 0)])
        with pytest.raises(InvalidGeometryError, match="zero area"):
            validate_building_polygon(line)
    
    def test_validate_solar_angles_valid(self):
        """Test solar angle validation with valid inputs."""
        validate_solar_angles(0, 45)
        validate_solar_angles(180, 90)
        validate_solar_angles(359.9, 0)
        validate_solar_angles(270, -45)
    
    def test_validate_solar_angles_elevation_out_of_range(self):
        """Test elevation validation rejects out-of-range values."""
        with pytest.raises(InvalidSolarAngleError, match="range"):
            validate_solar_angles(180, 91)
        
        with pytest.raises(InvalidSolarAngleError, match="range"):
            validate_solar_angles(180, -91)
    
    def test_validate_solar_angles_type_error(self):
        """Test solar angle validation rejects non-numeric types."""
        with pytest.raises(TypeError, match="numeric"):
            validate_solar_angles("180", 45)
        
        with pytest.raises(TypeError, match="numeric"):
            validate_solar_angles(180, "45")


class TestShadowDisplacement:
    """Test shadow displacement calculation."""
    
    def test_displacement_at_45_degrees(self):
        """Test shadow displacement at 45° elevation."""
        # At 45°, shadow length = height / tan(45°) = height
        # For 20m building: shadow = 20m
        dx, dy = calculate_shadow_displacement(20, azimuth=180, elevation=45)
        
        # Shadow points north (azimuth 180° = south sun, shadow to north)
        # Shadow azimuth = 180 + 180 = 360 = 0° (north)
        # dx = 20 * sin(0) = 0
        # dy = 20 * cos(0) = 20
        assert abs(dx) < 0.1  # Close to 0
        assert abs(dy - 20) < 0.1  # Close to 20
    
    def test_displacement_at_90_degrees(self):
        """Test shadow displacement when sun is directly overhead."""
        # At 90° elevation, shadow length ≈ 0
        dx, dy = calculate_shadow_displacement(20, azimuth=180, elevation=90)
        
        assert abs(dx) < 0.1
        assert abs(dy) < 0.1
    
    def test_displacement_low_sun_angle(self):
        """Test shadow displacement at low sun angle (long shadow)."""
        # At 10° elevation, shadow is very long
        dx, dy = calculate_shadow_displacement(20, azimuth=180, elevation=10)
        
        shadow_length = math.sqrt(dx**2 + dy**2)
        expected_length = 20 / math.tan(math.radians(10))
        
        assert abs(shadow_length - expected_length) < 1.0
    
    def test_displacement_sun_below_horizon(self):
        """Test that sun below horizon returns zero displacement."""
        dx, dy = calculate_shadow_displacement(20, azimuth=180, elevation=0)
        assert dx == 0 and dy == 0
        
        dx, dy = calculate_shadow_displacement(20, azimuth=180, elevation=-10)
        assert dx == 0 and dy == 0
    
    def test_displacement_different_azimuths(self):
        """Test displacement for different sun directions."""
        height = 20
        elevation = 45
        
        # North (azimuth 0°): shadow to south
        dx_n, dy_n = calculate_shadow_displacement(height, azimuth=0, elevation=elevation)
        assert abs(dx_n) < 0.1  # dx ≈ 0
        assert dy_n < 0  # Shadow points south (negative Y)
        
        # East (azimuth 90°): shadow to west
        dx_e, dy_e = calculate_shadow_displacement(height, azimuth=90, elevation=elevation)
        assert dx_e < 0  # Shadow points west (negative X)
        assert abs(dy_e) < 0.1  # dy ≈ 0
        
        # South (azimuth 180°): shadow to north
        dx_s, dy_s = calculate_shadow_displacement(height, azimuth=180, elevation=elevation)
        assert abs(dx_s) < 0.1  # dx ≈ 0
        assert dy_s > 0  # Shadow points north (positive Y)
        
        # West (azimuth 270°): shadow to east
        dx_w, dy_w = calculate_shadow_displacement(height, azimuth=270, elevation=elevation)
        assert dx_w > 0  # Shadow points east (positive X)
        assert abs(dy_w) < 0.1  # dy ≈ 0


class TestProjectPolygonVertices:
    """Test polygon vertex projection."""
    
    def test_project_square(self):
        """Test projecting a square polygon."""
        square = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
        
        # Project by (5, 5)
        projected = project_polygon_vertices(square, dx=5, dy=5)
        
        expected_coords = [(5, 5), (15, 5), (15, 15), (5, 15), (5, 5)]
        assert list(projected.exterior.coords) == expected_coords
    
    def test_project_preserves_shape(self):
        """Test that projection preserves shape (translation only)."""
        polygon = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
        projected = project_polygon_vertices(polygon, dx=3, dy=7)
        
        # Area should be preserved
        assert abs(polygon.area - projected.area) < 0.01
    
    def test_project_zero_displacement(self):
        """Test projection with zero displacement."""
        polygon = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
        projected = project_polygon_vertices(polygon, dx=0, dy=0)
        
        # Should be identical
        assert list(polygon.exterior.coords) == list(projected.exterior.coords)


class TestCalculateShadow:
    """Test shadow calculation function."""
    
    @pytest.fixture
    def square_building(self):
        """10x10m square building."""
        return Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
    
    def test_shadow_basic(self, square_building):
        """Test basic shadow calculation."""
        shadow = calculate_shadow(square_building, height_meters=20, azimuth=180, elevation=45)
        
        assert isinstance(shadow, Polygon)
        assert not shadow.is_empty
        assert shadow.area > square_building.area
    
    def test_shadow_contains_building(self, square_building):
        """Test that shadow polygon contains the building footprint."""
        shadow = calculate_shadow(square_building, height_meters=20, azimuth=180, elevation=45)
        
        # Building should be contained within or equal to shadow
        assert square_building.intersection(shadow).area == square_building.area
    
    def test_shadow_larger_at_low_sun(self, square_building):
        """Test that shadow is larger at lower sun angles."""
        shadow_high = calculate_shadow(square_building, height_meters=20, azimuth=180, elevation=60)
        shadow_low = calculate_shadow(square_building, height_meters=20, azimuth=180, elevation=30)
        
        assert shadow_low.area > shadow_high.area
    
    def test_shadow_direction(self, square_building):
        """Test that shadow extends in correct direction."""
        # Sun from south (azimuth=180), shadow should extend north
        shadow = calculate_shadow(square_building, height_meters=20, azimuth=180, elevation=45)
        
        # Shadow centroid should be north of building centroid
        building_centroid = square_building.centroid
        shadow_centroid = shadow.centroid
        
        assert shadow_centroid.y > building_centroid.y
    
    def test_shadow_sun_overhead(self, square_building):
        """Test shadow when sun is directly overhead."""
        shadow = calculate_shadow(square_building, height_meters=20, azimuth=180, elevation=90)
        
        # Shadow should be minimal (approximately equal to building)
        assert abs(shadow.area - square_building.area) < 10  # Allow small difference
    
    def test_shadow_sun_below_horizon(self, square_building):
        """Test that no shadow when sun is below horizon."""
        shadow = calculate_shadow(square_building, height_meters=20, azimuth=180, elevation=-10)
        
        assert shadow.is_empty
    
    def test_shadow_sun_at_horizon(self, square_building):
        """Test shadow when sun is exactly at horizon."""
        shadow = calculate_shadow(square_building, height_meters=20, azimuth=180, elevation=0)
        
        assert shadow.is_empty
    
    def test_shadow_taller_building(self, square_building):
        """Test that taller buildings cast longer shadows."""
        shadow_short = calculate_shadow(square_building, height_meters=10, azimuth=180, elevation=45)
        shadow_tall = calculate_shadow(square_building, height_meters=30, azimuth=180, elevation=45)
        
        assert shadow_tall.area > shadow_short.area
    
    def test_shadow_invalid_height(self, square_building):
        """Test that negative/zero height raises error."""
        with pytest.raises(ValueError, match="positive"):
            calculate_shadow(square_building, height_meters=0, azimuth=180, elevation=45)
        
        with pytest.raises(ValueError, match="positive"):
            calculate_shadow(square_building, height_meters=-10, azimuth=180, elevation=45)
    
    def test_shadow_invalid_polygon(self):
        """Test that invalid polygon raises error."""
        with pytest.raises(InvalidGeometryError):
            calculate_shadow(Polygon(), height_meters=20, azimuth=180, elevation=45)
    
    def test_shadow_skip_validation(self, square_building):
        """Test that validation can be skipped."""
        # Should work even with validation disabled
        shadow = calculate_shadow(
            square_building,
            height_meters=20,
            azimuth=180,
            elevation=45,
            validate=False
        )
        assert not shadow.is_empty


class TestCalculateShadowsBatch:
    """Test batch shadow calculation."""
    
    def test_batch_basic(self):
        """Test basic batch calculation."""
        buildings = [
            {'footprint': Polygon([(0, 0), (10, 0), (10, 10), (0, 10)]), 'height': 20},
            {'footprint': Polygon([(20, 0), (30, 0), (30, 15), (20, 15)]), 'height': 15},
        ]
        
        shadows = calculate_shadows_batch(buildings, azimuth=180, elevation=45)
        
        assert len(shadows) == 2
        assert all(isinstance(s, Polygon) for s in shadows)
        assert all(not s.is_empty for s in shadows)
    
    def test_batch_empty_list(self):
        """Test batch calculation with empty list."""
        shadows = calculate_shadows_batch([], azimuth=180, elevation=45)
        assert shadows == []
    
    def test_batch_sun_below_horizon(self):
        """Test batch calculation returns empty polygons when sun below horizon."""
        buildings = [
            {'footprint': Polygon([(0, 0), (10, 0), (10, 10), (0, 10)]), 'height': 20},
            {'footprint': Polygon([(20, 0), (30, 0), (30, 15), (20, 15)]), 'height': 15},
        ]
        
        shadows = calculate_shadows_batch(buildings, azimuth=180, elevation=-10)
        
        assert len(shadows) == 2
        assert all(s.is_empty for s in shadows)
    
    def test_batch_mixed_heights(self):
        """Test batch calculation with varying building heights."""
        buildings = [
            {'footprint': Polygon([(0, 0), (10, 0), (10, 10), (0, 10)]), 'height': 10},
            {'footprint': Polygon([(20, 0), (30, 0), (30, 10), (20, 10)]), 'height': 20},
            {'footprint': Polygon([(40, 0), (50, 0), (50, 10), (40, 10)]), 'height': 30},
        ]
        
        shadows = calculate_shadows_batch(buildings, azimuth=180, elevation=45)
        
        # Taller buildings should have larger shadows
        assert shadows[2].area > shadows[1].area > shadows[0].area
    
    def test_batch_zero_height_building(self):
        """Test batch calculation handles zero-height buildings."""
        buildings = [
            {'footprint': Polygon([(0, 0), (10, 0), (10, 10), (0, 10)]), 'height': 20},
            {'footprint': Polygon([(20, 0), (30, 0), (30, 10), (20, 10)]), 'height': 0},
        ]
        
        shadows = calculate_shadows_batch(buildings, azimuth=180, elevation=45)
        
        assert not shadows[0].is_empty
        assert shadows[1].is_empty


class TestMergeShadows:
    """Test shadow merging function."""
    
    def test_merge_non_overlapping(self):
        """Test merging non-overlapping shadows."""
        shadow1 = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
        shadow2 = Polygon([(20, 0), (30, 0), (30, 10), (20, 10)])
        
        merged = merge_shadows([shadow1, shadow2])
        
        # Should be a MultiPolygon or area should equal sum
        total_area = shadow1.area + shadow2.area
        assert abs(merged.area - total_area) < 0.01
    
    def test_merge_overlapping(self):
        """Test merging overlapping shadows."""
        shadow1 = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
        shadow2 = Polygon([(5, 5), (15, 5), (15, 15), (5, 15)])
        
        merged = merge_shadows([shadow1, shadow2])
        
        # Merged area should be less than sum due to overlap
        total_area = shadow1.area + shadow2.area
        assert merged.area < total_area
        assert merged.area > max(shadow1.area, shadow2.area)
    
    def test_merge_empty_list(self):
        """Test merging empty list."""
        merged = merge_shadows([])
        assert merged.is_empty
    
    def test_merge_with_empty_polygons(self):
        """Test merging with some empty polygons."""
        shadow1 = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
        shadow2 = Polygon()  # Empty
        shadow3 = Polygon([(20, 0), (30, 0), (30, 10), (20, 10)])
        
        merged = merge_shadows([shadow1, shadow2, shadow3])
        
        # Should only merge non-empty shadows
        expected_area = shadow1.area + shadow3.area
        assert abs(merged.area - expected_area) < 0.01
    
    def test_merge_all_empty(self):
        """Test merging all empty polygons."""
        shadows = [Polygon(), Polygon(), Polygon()]
        merged = merge_shadows(shadows)
        assert merged.is_empty


class TestExceptionHierarchy:
    """Test custom exception hierarchy."""
    
    def test_invalid_geometry_is_shadow_projection_error(self):
        """Test InvalidGeometryError inherits from ShadowProjectionError."""
        assert issubclass(InvalidGeometryError, ShadowProjectionError)
    
    def test_invalid_solar_angle_is_shadow_projection_error(self):
        """Test InvalidSolarAngleError inherits from ShadowProjectionError."""
        assert issubclass(InvalidSolarAngleError, ShadowProjectionError)
    
    def test_can_catch_with_base_exception(self):
        """Test that base exception catches specific errors."""
        # Test catching InvalidGeometryError
        try:
            calculate_shadow(Polygon(), height_meters=20, azimuth=180, elevation=45)
        except ShadowProjectionError:
            pass  # Successfully caught
        
        # Test catching InvalidSolarAngleError
        building = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
        try:
            calculate_shadow(building, height_meters=20, azimuth=180, elevation=100)
        except ShadowProjectionError:
            pass  # Successfully caught


class TestEdgeCases:
    """Test edge cases and special scenarios."""
    
    def test_very_low_sun_angle(self):
        """Test shadow calculation at very low sun angle (1°)."""
        building = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
        
        # Should handle without crashing (may cap shadow length)
        shadow = calculate_shadow(building, height_meters=20, azimuth=180, elevation=1)
        
        assert isinstance(shadow, Polygon)
        # Shadow should be very long but not infinite
        assert shadow.area < 1e6  # Less than 1 km²
    
    def test_rectangular_building(self):
        """Test shadow for rectangular (non-square) building."""
        building = Polygon([(0, 0), (20, 0), (20, 5), (0, 5)])
        shadow = calculate_shadow(building, height_meters=15, azimuth=180, elevation=45)
        
        assert not shadow.is_empty
        assert shadow.area > building.area
    
    def test_l_shaped_building(self):
        """Test shadow for L-shaped building."""
        # L-shaped building
        coords = [(0, 0), (10, 0), (10, 5), (5, 5), (5, 10), (0, 10)]
        building = Polygon(coords)
        
        shadow = calculate_shadow(building, height_meters=20, azimuth=180, elevation=45)
        
        assert not shadow.is_empty
        assert shadow.area > building.area


if __name__ == '__main__':
    """Run tests with pytest."""
    pytest.main([__file__, '-v', '--tb=short'])
