"""
Solar Position Module
=====================

Calculate sun azimuth and elevation angles for any geographic location and time.

This module uses the pysolar library to compute solar position, with robust
validation for geographic coordinates and datetime inputs.

Typical usage example:
    >>> from datetime import datetime
    >>> import pytz
    >>> 
    >>> # Calculate sun position for Bengaluru at noon IST
    >>> lat, lon = 12.9716, 77.5946
    >>> dt = datetime(2026, 1, 27, 12, 0, 0, tzinfo=pytz.timezone('Asia/Kolkata'))
    >>> result = get_sun_position(lat, lon, dt)
    >>> print(f"Azimuth: {result['azimuth']:.2f}°, Elevation: {result['elevation']:.2f}°")
"""

from datetime import datetime
from typing import Dict, Union
import pytz
from pysolar import solar


class SolarPositionError(Exception):
    """Base exception for solar position calculation errors."""
    pass


class InvalidCoordinateError(SolarPositionError):
    """Raised when latitude or longitude is out of valid range."""
    pass


class InvalidDateTimeError(SolarPositionError):
    """Raised when datetime is invalid or missing timezone information."""
    pass


def validate_latitude(lat: float) -> None:
    """
    Validate latitude coordinate.
    
    Args:
        lat: Latitude in decimal degrees.
        
    Raises:
        InvalidCoordinateError: If latitude is not in range [-90, 90].
        TypeError: If latitude is not a numeric type.
    """
    if not isinstance(lat, (int, float)):
        raise TypeError(f"Latitude must be numeric, got {type(lat).__name__}")
    
    if not -90 <= lat <= 90:
        raise InvalidCoordinateError(
            f"Latitude must be in range [-90, 90], got {lat}"
        )


def validate_longitude(lon: float) -> None:
    """
    Validate longitude coordinate.
    
    Args:
        lon: Longitude in decimal degrees.
        
    Raises:
        InvalidCoordinateError: If longitude is not in range [-180, 180].
        TypeError: If longitude is not a numeric type.
    """
    if not isinstance(lon, (int, float)):
        raise TypeError(f"Longitude must be numeric, got {type(lon).__name__}")
    
    if not -180 <= lon <= 180:
        raise InvalidCoordinateError(
            f"Longitude must be in range [-180, 180], got {lon}"
        )


def validate_datetime(dt: datetime) -> None:
    """
    Validate datetime object.
    
    Args:
        dt: Python datetime object.
        
    Raises:
        InvalidDateTimeError: If datetime is missing timezone information.
        TypeError: If dt is not a datetime object.
    """
    if not isinstance(dt, datetime):
        raise TypeError(f"dt must be a datetime object, got {type(dt).__name__}")
    
    if dt.tzinfo is None or dt.tzinfo.utcoffset(dt) is None:
        raise InvalidDateTimeError(
            "Datetime must be timezone-aware. Use pytz or datetime.timezone to add timezone info."
        )


def get_sun_position(
    latitude: float,
    longitude: float,
    dt: datetime,
    validate: bool = True
) -> Dict[str, float]:
    """
    Calculate sun azimuth and elevation for a given location and time.
    
    The azimuth is measured clockwise from north (0° = North, 90° = East,
    180° = South, 270° = West). Elevation is the angle above the horizon
    (0° = horizon, 90° = directly overhead, negative = below horizon).
    
    Args:
        latitude: Latitude in decimal degrees, range [-90, 90].
                  Positive = North, Negative = South.
        longitude: Longitude in decimal degrees, range [-180, 180].
                   Positive = East, Negative = West.
        dt: Timezone-aware datetime object representing the observation time.
        validate: If True, validate inputs before calculation. Default: True.
        
    Returns:
        Dictionary with keys:
            - 'azimuth': Sun azimuth angle in degrees [0, 360).
            - 'elevation': Sun elevation angle in degrees [-90, 90].
            - 'is_daylight': Boolean indicating if sun is above horizon.
            
    Raises:
        InvalidCoordinateError: If latitude or longitude is out of range.
        InvalidDateTimeError: If datetime is missing timezone information.
        TypeError: If inputs are of incorrect type.
        
    Examples:
        >>> import pytz
        >>> from datetime import datetime
        >>> 
        >>> # Bengaluru at 2 PM IST on Jan 27, 2026
        >>> lat, lon = 12.9716, 77.5946
        >>> ist = pytz.timezone('Asia/Kolkata')
        >>> dt = datetime(2026, 1, 27, 14, 0, 0, tzinfo=ist)
        >>> result = get_sun_position(lat, lon, dt)
        >>> print(result)
        {'azimuth': 215.34, 'elevation': 42.12, 'is_daylight': True}
        
        >>> # Check sunrise/sunset
        >>> if result['is_daylight']:
        >>>     print("The sun is currently visible")
    """
    # Validate inputs if requested
    if validate:
        validate_latitude(latitude)
        validate_longitude(longitude)
        validate_datetime(dt)
    
    # Calculate solar position using pysolar
    # Note: pysolar's get_azimuth returns degrees from north (0-360)
    azimuth = solar.get_azimuth(latitude, longitude, dt)
    elevation = solar.get_altitude(latitude, longitude, dt)
    
    # Normalize azimuth to [0, 360) range
    azimuth = azimuth % 360
    
    return {
        'azimuth': round(azimuth, 2),
        'elevation': round(elevation, 2),
        'is_daylight': elevation > 0
    }


def get_sun_position_bulk(
    latitude: float,
    longitude: float,
    datetimes: list[datetime],
    validate: bool = True
) -> list[Dict[str, Union[float, bool, datetime]]]:
    """
    Calculate sun positions for multiple datetimes at the same location.
    
    This is more efficient than calling get_sun_position() repeatedly,
    as coordinate validation is performed only once.
    
    Args:
        latitude: Latitude in decimal degrees.
        longitude: Longitude in decimal degrees.
        datetimes: List of timezone-aware datetime objects.
        validate: If True, validate inputs before calculation.
        
    Returns:
        List of dictionaries, each containing:
            - 'datetime': The input datetime
            - 'azimuth': Sun azimuth angle in degrees
            - 'elevation': Sun elevation angle in degrees
            - 'is_daylight': Boolean indicating if sun is above horizon
            
    Raises:
        InvalidCoordinateError: If coordinates are invalid.
        InvalidDateTimeError: If any datetime is invalid.
        
    Examples:
        >>> import pytz
        >>> from datetime import datetime, timedelta
        >>> 
        >>> lat, lon = 12.9716, 77.5946
        >>> ist = pytz.timezone('Asia/Kolkata')
        >>> base = datetime(2026, 1, 27, 6, 0, 0, tzinfo=ist)
        >>> 
        >>> # Calculate sun position every hour from 6 AM to 6 PM
        >>> times = [base + timedelta(hours=h) for h in range(13)]
        >>> results = get_sun_position_bulk(lat, lon, times)
        >>> for r in results:
        >>>     print(f"{r['datetime'].hour}:00 - Elevation: {r['elevation']:.1f}°")
    """
    # Validate coordinates once
    if validate:
        validate_latitude(latitude)
        validate_longitude(longitude)
        
        # Validate all datetimes
        for dt in datetimes:
            validate_datetime(dt)
    
    results = []
    for dt in datetimes:
        position = get_sun_position(latitude, longitude, dt, validate=False)
        results.append({
            'datetime': dt,
            **position
        })
    
    return results


def is_sun_visible(
    latitude: float,
    longitude: float,
    dt: datetime,
    elevation_threshold: float = 0.0
) -> bool:
    """
    Check if the sun is visible (above horizon) at a given location and time.
    
    Args:
        latitude: Latitude in decimal degrees.
        longitude: Longitude in decimal degrees.
        dt: Timezone-aware datetime object.
        elevation_threshold: Minimum elevation angle (degrees) to consider
                           sun as visible. Default: 0.0 (horizon).
                           Use positive values for civil/nautical/astronomical twilight.
        
    Returns:
        True if sun elevation is above threshold, False otherwise.
        
    Examples:
        >>> # Check if sun is visible in Bengaluru
        >>> is_visible = is_sun_visible(12.9716, 77.5946, datetime.now(pytz.UTC))
        >>> 
        >>> # Check for civil twilight (sun at least 6° below horizon)
        >>> is_twilight = is_sun_visible(12.9716, 77.5946, dt, elevation_threshold=-6)
    """
    result = get_sun_position(latitude, longitude, dt)
    return result['elevation'] > elevation_threshold


if __name__ == '__main__':
    """
    Example usage and demonstration.
    """
    import pytz
    
    # Bengaluru coordinates
    BENGALURU_LAT = 12.9716
    BENGALURU_LON = 77.5946
    
    # Current time in IST
    ist = pytz.timezone('Asia/Kolkata')
    now = datetime.now(ist)
    
    print("=" * 60)
    print("Solar Position Calculator - Demo")
    print("=" * 60)
    print(f"\nLocation: Bengaluru ({BENGALURU_LAT}°N, {BENGALURU_LON}°E)")
    print(f"Time: {now.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    print("-" * 60)
    
    # Calculate sun position
    result = get_sun_position(BENGALURU_LAT, BENGALURU_LON, now)
    
    print(f"\nSun Azimuth:   {result['azimuth']:>7.2f}° (from North)")
    print(f"Sun Elevation: {result['elevation']:>7.2f}° (above horizon)")
    print(f"Is Daylight:   {result['is_daylight']}")
    
    # Direction mapping
    azimuth = result['azimuth']
    if 337.5 <= azimuth or azimuth < 22.5:
        direction = "North"
    elif 22.5 <= azimuth < 67.5:
        direction = "Northeast"
    elif 67.5 <= azimuth < 112.5:
        direction = "East"
    elif 112.5 <= azimuth < 157.5:
        direction = "Southeast"
    elif 157.5 <= azimuth < 202.5:
        direction = "South"
    elif 202.5 <= azimuth < 247.5:
        direction = "Southwest"
    elif 247.5 <= azimuth < 292.5:
        direction = "West"
    else:
        direction = "Northwest"
    
    print(f"\nSun Direction: {direction}")
    
    if result['is_daylight']:
        print("\n✓ The sun is currently visible above the horizon")
    else:
        print("\n✗ The sun is currently below the horizon (nighttime)")
    
    print("\n" + "=" * 60)
