"""
Unit Tests for Solar Position Module
=====================================

Comprehensive test suite for sun.py including validation, edge cases,
and solar position calculations.

Run with: pytest test_sun.py -v
"""

import pytest
from datetime import datetime, timezone
import pytz
from sun import (
    get_sun_position,
    get_sun_position_bulk,
    is_sun_visible,
    validate_latitude,
    validate_longitude,
    validate_datetime,
    InvalidCoordinateError,
    InvalidDateTimeError,
    SolarPositionError
)


class TestValidation:
    """Test input validation functions."""
    
    def test_validate_latitude_valid(self):
        """Test latitude validation with valid inputs."""
        validate_latitude(0)
        validate_latitude(90)
        validate_latitude(-90)
        validate_latitude(45.5)
        validate_latitude(-45.5)
    
    def test_validate_latitude_out_of_range(self):
        """Test latitude validation rejects out-of-range values."""
        with pytest.raises(InvalidCoordinateError, match="range"):
            validate_latitude(91)
        
        with pytest.raises(InvalidCoordinateError, match="range"):
            validate_latitude(-91)
        
        with pytest.raises(InvalidCoordinateError, match="range"):
            validate_latitude(200)
    
    def test_validate_latitude_type_error(self):
        """Test latitude validation rejects non-numeric types."""
        with pytest.raises(TypeError, match="numeric"):
            validate_latitude("45")
        
        with pytest.raises(TypeError, match="numeric"):
            validate_latitude(None)
        
        with pytest.raises(TypeError, match="numeric"):
            validate_latitude([45])
    
    def test_validate_longitude_valid(self):
        """Test longitude validation with valid inputs."""
        validate_longitude(0)
        validate_longitude(180)
        validate_longitude(-180)
        validate_longitude(77.5946)
        validate_longitude(-122.4194)
    
    def test_validate_longitude_out_of_range(self):
        """Test longitude validation rejects out-of-range values."""
        with pytest.raises(InvalidCoordinateError, match="range"):
            validate_longitude(181)
        
        with pytest.raises(InvalidCoordinateError, match="range"):
            validate_longitude(-181)
        
        with pytest.raises(InvalidCoordinateError, match="range"):
            validate_longitude(360)
    
    def test_validate_longitude_type_error(self):
        """Test longitude validation rejects non-numeric types."""
        with pytest.raises(TypeError, match="numeric"):
            validate_longitude("77.5946")
        
        with pytest.raises(TypeError, match="numeric"):
            validate_longitude(None)
    
    def test_validate_datetime_valid(self):
        """Test datetime validation with valid timezone-aware datetimes."""
        # UTC timezone
        validate_datetime(datetime(2026, 1, 27, 12, 0, 0, tzinfo=timezone.utc))
        
        # Pytz timezone
        ist = pytz.timezone('Asia/Kolkata')
        validate_datetime(datetime(2026, 1, 27, 12, 0, 0, tzinfo=ist))
        
        # Current time with timezone
        validate_datetime(datetime.now(timezone.utc))
    
    def test_validate_datetime_naive(self):
        """Test datetime validation rejects naive datetimes."""
        with pytest.raises(InvalidDateTimeError, match="timezone-aware"):
            validate_datetime(datetime(2026, 1, 27, 12, 0, 0))
        
        with pytest.raises(InvalidDateTimeError, match="timezone-aware"):
            validate_datetime(datetime.now())
    
    def test_validate_datetime_type_error(self):
        """Test datetime validation rejects non-datetime types."""
        with pytest.raises(TypeError, match="datetime object"):
            validate_datetime("2026-01-27")
        
        with pytest.raises(TypeError, match="datetime object"):
            validate_datetime(1706344800)
        
        with pytest.raises(TypeError, match="datetime object"):
            validate_datetime(None)


class TestGetSunPosition:
    """Test get_sun_position function."""
    
    @pytest.fixture
    def bengaluru_coords(self):
        """Bengaluru coordinates."""
        return {'lat': 12.9716, 'lon': 77.5946}
    
    @pytest.fixture
    def noon_ist(self):
        """Noon IST on Jan 27, 2026."""
        ist = pytz.timezone('Asia/Kolkata')
        return datetime(2026, 1, 27, 12, 0, 0, tzinfo=ist)
    
    def test_returns_dict_with_required_keys(self, bengaluru_coords, noon_ist):
        """Test that result contains all required keys."""
        result = get_sun_position(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            noon_ist
        )
        
        assert isinstance(result, dict)
        assert 'azimuth' in result
        assert 'elevation' in result
        assert 'is_daylight' in result
    
    def test_values_are_numeric(self, bengaluru_coords, noon_ist):
        """Test that azimuth and elevation are numeric."""
        result = get_sun_position(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            noon_ist
        )
        
        assert isinstance(result['azimuth'], (int, float))
        assert isinstance(result['elevation'], (int, float))
        assert isinstance(result['is_daylight'], bool)
    
    def test_azimuth_range(self, bengaluru_coords, noon_ist):
        """Test that azimuth is in valid range [0, 360)."""
        result = get_sun_position(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            noon_ist
        )
        
        assert 0 <= result['azimuth'] < 360
    
    def test_elevation_range(self, bengaluru_coords, noon_ist):
        """Test that elevation is in valid range [-90, 90]."""
        result = get_sun_position(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            noon_ist
        )
        
        assert -90 <= result['elevation'] <= 90
    
    def test_noon_high_elevation(self, bengaluru_coords):
        """Test that sun elevation is high around solar noon."""
        ist = pytz.timezone('Asia/Kolkata')
        # Solar noon is approximately 12:30 PM IST for Bengaluru
        solar_noon = datetime(2026, 1, 27, 12, 30, 0, tzinfo=ist)
        
        result = get_sun_position(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            solar_noon
        )
        
        # At latitude 12.97°N in January, sun should be fairly high at noon
        assert result['elevation'] > 40
        assert result['is_daylight'] is True
    
    def test_midnight_negative_elevation(self, bengaluru_coords):
        """Test that sun elevation is negative at midnight."""
        ist = pytz.timezone('Asia/Kolkata')
        midnight = datetime(2026, 1, 27, 0, 0, 0, tzinfo=ist)
        
        result = get_sun_position(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            midnight
        )
        
        assert result['elevation'] < 0
        assert result['is_daylight'] is False
    
    def test_north_pole_summer_solstice(self):
        """Test 24-hour daylight at North Pole during summer solstice."""
        utc = pytz.UTC
        # June 21, 2026 - Summer solstice
        summer_solstice = datetime(2026, 6, 21, 12, 0, 0, tzinfo=utc)
        
        result = get_sun_position(90, 0, summer_solstice)
        
        # Sun should be visible at North Pole
        assert result['is_daylight'] is True
        assert result['elevation'] > 0
    
    def test_equator_equinox(self):
        """Test sun at zenith on equator during equinox."""
        utc = pytz.UTC
        # March 20, 2026 - Vernal equinox (approximate)
        equinox = datetime(2026, 3, 20, 12, 0, 0, tzinfo=utc)
        
        result = get_sun_position(0, 0, equinox)
        
        # Sun should be nearly overhead at equator during equinox noon
        assert result['elevation'] > 80
    
    def test_invalid_latitude(self, noon_ist):
        """Test that invalid latitude raises error."""
        with pytest.raises(InvalidCoordinateError):
            get_sun_position(100, 77.5946, noon_ist)
    
    def test_invalid_longitude(self, bengaluru_coords, noon_ist):
        """Test that invalid longitude raises error."""
        with pytest.raises(InvalidCoordinateError):
            get_sun_position(bengaluru_coords['lat'], 200, noon_ist)
    
    def test_naive_datetime(self, bengaluru_coords):
        """Test that naive datetime raises error."""
        naive_dt = datetime(2026, 1, 27, 12, 0, 0)
        
        with pytest.raises(InvalidDateTimeError):
            get_sun_position(
                bengaluru_coords['lat'],
                bengaluru_coords['lon'],
                naive_dt
            )
    
    def test_skip_validation(self, bengaluru_coords, noon_ist):
        """Test that validation can be skipped."""
        # This should work even with validation disabled
        result = get_sun_position(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            noon_ist,
            validate=False
        )
        
        assert 'azimuth' in result
        assert 'elevation' in result


class TestGetSunPositionBulk:
    """Test get_sun_position_bulk function."""
    
    @pytest.fixture
    def bengaluru_coords(self):
        """Bengaluru coordinates."""
        return {'lat': 12.9716, 'lon': 77.5946}
    
    def test_returns_list(self, bengaluru_coords):
        """Test that result is a list."""
        ist = pytz.timezone('Asia/Kolkata')
        times = [
            datetime(2026, 1, 27, 6, 0, 0, tzinfo=ist),
            datetime(2026, 1, 27, 12, 0, 0, tzinfo=ist),
            datetime(2026, 1, 27, 18, 0, 0, tzinfo=ist),
        ]
        
        results = get_sun_position_bulk(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            times
        )
        
        assert isinstance(results, list)
        assert len(results) == 3
    
    def test_each_result_has_datetime(self, bengaluru_coords):
        """Test that each result includes the datetime."""
        ist = pytz.timezone('Asia/Kolkata')
        times = [
            datetime(2026, 1, 27, 6, 0, 0, tzinfo=ist),
            datetime(2026, 1, 27, 12, 0, 0, tzinfo=ist),
        ]
        
        results = get_sun_position_bulk(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            times
        )
        
        for i, result in enumerate(results):
            assert 'datetime' in result
            assert result['datetime'] == times[i]
            assert 'azimuth' in result
            assert 'elevation' in result
            assert 'is_daylight' in result
    
    def test_empty_list(self, bengaluru_coords):
        """Test with empty datetime list."""
        results = get_sun_position_bulk(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            []
        )
        
        assert results == []
    
    def test_elevation_increases_then_decreases(self, bengaluru_coords):
        """Test that elevation increases toward noon then decreases."""
        ist = pytz.timezone('Asia/Kolkata')
        times = [
            datetime(2026, 1, 27, h, 0, 0, tzinfo=ist)
            for h in range(6, 19)  # 6 AM to 6 PM
        ]
        
        results = get_sun_position_bulk(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            times
        )
        
        elevations = [r['elevation'] for r in results]
        
        # Find max elevation index
        max_idx = elevations.index(max(elevations))
        
        # Elevation should increase before max
        for i in range(max_idx - 1):
            assert elevations[i] < elevations[i + 1]
        
        # Elevation should decrease after max
        for i in range(max_idx, len(elevations) - 1):
            assert elevations[i] > elevations[i + 1]


class TestIsSunVisible:
    """Test is_sun_visible function."""
    
    @pytest.fixture
    def bengaluru_coords(self):
        """Bengaluru coordinates."""
        return {'lat': 12.9716, 'lon': 77.5946}
    
    def test_visible_at_noon(self, bengaluru_coords):
        """Test sun is visible at noon."""
        ist = pytz.timezone('Asia/Kolkata')
        noon = datetime(2026, 1, 27, 12, 0, 0, tzinfo=ist)
        
        assert is_sun_visible(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            noon
        ) is True
    
    def test_not_visible_at_midnight(self, bengaluru_coords):
        """Test sun is not visible at midnight."""
        ist = pytz.timezone('Asia/Kolkata')
        midnight = datetime(2026, 1, 27, 0, 0, 0, tzinfo=ist)
        
        assert is_sun_visible(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            midnight
        ) is False
    
    def test_custom_threshold(self, bengaluru_coords):
        """Test with custom elevation threshold."""
        ist = pytz.timezone('Asia/Kolkata')
        # Dawn/dusk time when sun is below horizon but sky is bright
        dawn = datetime(2026, 1, 27, 6, 15, 0, tzinfo=ist)
        
        # Sun might be just below horizon
        result = get_sun_position(
            bengaluru_coords['lat'],
            bengaluru_coords['lon'],
            dawn
        )
        
        # If elevation is between -6 and 0, test twilight threshold
        if -6 < result['elevation'] < 0:
            # Not visible with default threshold
            assert is_sun_visible(
                bengaluru_coords['lat'],
                bengaluru_coords['lon'],
                dawn,
                elevation_threshold=0
            ) is False
            
            # Visible with civil twilight threshold (-6°)
            assert is_sun_visible(
                bengaluru_coords['lat'],
                bengaluru_coords['lon'],
                dawn,
                elevation_threshold=-6
            ) is True


class TestExceptionHierarchy:
    """Test custom exception hierarchy."""
    
    def test_invalid_coordinate_is_solar_position_error(self):
        """Test InvalidCoordinateError inherits from SolarPositionError."""
        assert issubclass(InvalidCoordinateError, SolarPositionError)
    
    def test_invalid_datetime_is_solar_position_error(self):
        """Test InvalidDateTimeError inherits from SolarPositionError."""
        assert issubclass(InvalidDateTimeError, SolarPositionError)
    
    def test_can_catch_with_base_exception(self):
        """Test that base exception catches specific errors."""
        ist = pytz.timezone('Asia/Kolkata')
        dt = datetime(2026, 1, 27, 12, 0, 0, tzinfo=ist)
        
        # Test catching InvalidCoordinateError
        try:
            get_sun_position(100, 77.5946, dt)
        except SolarPositionError:
            pass  # Successfully caught
        
        # Test catching InvalidDateTimeError
        naive_dt = datetime(2026, 1, 27, 12, 0, 0)
        try:
            get_sun_position(12.9716, 77.5946, naive_dt)
        except SolarPositionError:
            pass  # Successfully caught


if __name__ == '__main__':
    """Run tests with pytest."""
    pytest.main([__file__, '-v', '--tb=short'])
