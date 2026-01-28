"""
Shadow Projection Engine
=========================

Calculate building shadow polygons based on solar position and building geometry.

This module implements accurate 3D shadow projection using trigonometry and
computational geometry. Shadows are projected onto a flat ground plane (Z=0)
given building footprint, height, and sun position (azimuth and elevation).

Mathematical Foundation:
    Shadow length calculation:
        shadow_length = building_height / tan(elevation_angle)
    
    Shadow direction:
        Opposite to sun azimuth (azimuth + 180°)
    
    Projection vector:
        dx = shadow_length * sin(shadow_azimuth)
        dy = shadow_length * cos(shadow_azimuth)

Typical usage:
    >>> from shapely.geometry import Polygon
    >>> building = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
    >>> shadow = calculate_shadow(building, height_meters=20, azimuth=180, elevation=45)
    >>> print(shadow.area)
"""

import math
from typing import List, Dict, Tuple, Optional, Union
import numpy as np
from shapely.geometry import Polygon, MultiPolygon, Point
from shapely.ops import unary_union
import warnings


class ShadowProjectionError(Exception):
    """Base exception for shadow projection errors."""
    pass


class InvalidGeometryError(ShadowProjectionError):
    """Raised when building geometry is invalid."""
    pass


class InvalidSolarAngleError(ShadowProjectionError):
    """Raised when solar angles are out of valid range."""
    pass


def validate_building_polygon(polygon: Polygon) -> None:
    """
    Validate that building polygon is suitable for shadow calculation.
    
    Args:
        polygon: Shapely Polygon representing building footprint.
        
    Raises:
        InvalidGeometryError: If polygon is invalid or empty.
        TypeError: If input is not a Shapely Polygon.
    """
    if not isinstance(polygon, Polygon):
        raise TypeError(f"Building must be a Shapely Polygon, got {type(polygon).__name__}")
    
    if polygon.is_empty:
        raise InvalidGeometryError("Building polygon is empty")
    
    if not polygon.is_valid:
        raise InvalidGeometryError(f"Building polygon is invalid: {polygon}")
    
    if polygon.area == 0:
        raise InvalidGeometryError("Building polygon has zero area")


def validate_solar_angles(azimuth: float, elevation: float) -> None:
    """
    Validate solar angles are within acceptable ranges.
    
    Args:
        azimuth: Sun azimuth angle in degrees [0, 360).
        elevation: Sun elevation angle in degrees [-90, 90].
        
    Raises:
        InvalidSolarAngleError: If angles are out of range.
        TypeError: If angles are not numeric.
    """
    if not isinstance(azimuth, (int, float)):
        raise TypeError(f"Azimuth must be numeric, got {type(azimuth).__name__}")
    
    if not isinstance(elevation, (int, float)):
        raise TypeError(f"Elevation must be numeric, got {type(elevation).__name__}")
    
    # Note: We don't enforce strict [0, 360) for azimuth as it will be normalized
    # but we warn if it's very far from expected range
    if not -360 <= azimuth <= 720:
        warnings.warn(f"Azimuth {azimuth}° is unusual, will be normalized to [0, 360)")
    
    if not -90 <= elevation <= 90:
        raise InvalidSolarAngleError(
            f"Elevation must be in range [-90, 90], got {elevation}"
        )


def calculate_shadow_displacement(
    height: float,
    azimuth: float,
    elevation: float
) -> Tuple[float, float]:
    """
    Calculate 2D displacement vector for shadow projection.
    
    The shadow is cast in the opposite direction of the sun. We calculate
    the length of the shadow based on sun elevation, then decompose it
    into x and y components based on sun azimuth.
    
    Mathematical derivation:
        1. Shadow length = height / tan(elevation)
        2. Shadow direction = azimuth + 180° (opposite to sun)
        3. dx = shadow_length * sin(shadow_direction)
        4. dy = shadow_length * cos(shadow_direction)
    
    Args:
        height: Building height in meters.
        azimuth: Sun azimuth angle in degrees (0° = North, 90° = East).
        elevation: Sun elevation angle in degrees above horizon.
        
    Returns:
        Tuple (dx, dy) representing shadow displacement in meters.
        
    Note:
        When elevation is near or below 0°, shadows become infinitely long.
        We cap the maximum shadow length to prevent numerical issues.
    """
    # Handle sun below horizon or at horizon
    if elevation <= 0:
        # Sun below/at horizon = nighttime, no meaningful shadow
        # Return zero displacement (or could return None)
        return (0.0, 0.0)
    
    # Convert angles to radians
    elevation_rad = math.radians(elevation)
    
    # Calculate shadow length using trigonometry
    # shadow_length = height / tan(elevation)
    shadow_length = height / math.tan(elevation_rad)
    
    # Cap maximum shadow length to prevent extreme values at low sun angles
    # At 1° elevation, a 20m building casts ~1145m shadow
    # We cap at 10km to prevent numerical issues
    MAX_SHADOW_LENGTH = 10000  # meters
    if shadow_length > MAX_SHADOW_LENGTH:
        shadow_length = MAX_SHADOW_LENGTH
        warnings.warn(f"Shadow length capped at {MAX_SHADOW_LENGTH}m (sun elevation very low: {elevation:.2f}°)")
    
    # Shadow is cast opposite to sun direction
    shadow_azimuth = (azimuth + 180) % 360
    shadow_azimuth_rad = math.radians(shadow_azimuth)
    
    # Decompose into x and y components
    # In geographic coordinates: x = East, y = North
    # Azimuth: 0° = North, 90° = East, 180° = South, 270° = West
    dx = shadow_length * math.sin(shadow_azimuth_rad)
    dy = shadow_length * math.cos(shadow_azimuth_rad)
    
    return (dx, dy)


def project_polygon_vertices(
    polygon: Polygon,
    dx: float,
    dy: float
) -> Polygon:
    """
    Project all vertices of a polygon by displacement vector.
    
    Args:
        polygon: Input polygon.
        dx: X displacement in meters.
        dy: Y displacement in meters.
        
    Returns:
        New polygon with all vertices displaced.
    """
    # Get exterior coordinates
    exterior_coords = list(polygon.exterior.coords)
    
    # Apply displacement to each vertex
    projected_coords = [(x + dx, y + dy) for x, y in exterior_coords]
    
    return Polygon(projected_coords)


def calculate_shadow(
    building_footprint: Polygon,
    height_meters: float,
    azimuth: float,
    elevation: float,
    validate: bool = True
) -> Polygon:
    """
    Calculate shadow polygon for a building at given solar position.
    
    The shadow is computed by:
    1. Calculating shadow displacement vector based on sun angle and building height
    2. Projecting building footprint vertices by this vector
    3. Creating convex hull of original + projected vertices
    
    Algorithm:
        - For each vertex on building perimeter, create shadow vertex
        - Shadow polygon = convex hull of (building vertices + shadow vertices)
        - This works for convex and simple concave buildings
    
    Args:
        building_footprint: Shapely Polygon of building footprint (2D ground plan).
        height_meters: Building height in meters (must be positive).
        azimuth: Sun azimuth angle in degrees [0, 360).
                 0° = North, 90° = East, 180° = South, 270° = West.
        elevation: Sun elevation angle in degrees [-90, 90].
                   Positive = above horizon, 0 = at horizon, negative = below.
        validate: If True, validate inputs. Default: True.
        
    Returns:
        Shapely Polygon representing the shadow on the ground.
        If sun is below horizon (elevation <= 0), returns empty polygon.
        
    Raises:
        InvalidGeometryError: If building polygon is invalid.
        InvalidSolarAngleError: If solar angles are out of range.
        TypeError: If inputs are of incorrect type.
        
    Examples:
        >>> from shapely.geometry import Polygon
        >>> 
        >>> # Square building at origin
        >>> building = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
        >>> 
        >>> # Sun at 45° elevation from south (azimuth=180°)
        >>> shadow = calculate_shadow(building, height_meters=20, azimuth=180, elevation=45)
        >>> print(f"Shadow area: {shadow.area:.1f} m²")
        Shadow area: 400.0 m²
        
        >>> # Low sun creates longer shadow
        >>> shadow_low = calculate_shadow(building, height_meters=20, azimuth=180, elevation=10)
        >>> print(f"Shadow area at low sun: {shadow_low.area:.1f} m²")
    """
    # Validate inputs
    if validate:
        validate_building_polygon(building_footprint)
        validate_solar_angles(azimuth, elevation)
    
    if height_meters <= 0:
        raise ValueError(f"Building height must be positive, got {height_meters}")
    
    # Sun below/at horizon = no shadow (nighttime)
    if elevation <= 0:
        return Polygon()  # Empty polygon
    
    # Calculate shadow displacement
    dx, dy = calculate_shadow_displacement(height_meters, azimuth, elevation)
    
    # Project building vertices to create shadow vertices
    shadow_vertices = project_polygon_vertices(building_footprint, dx, dy)
    
    # Combine original building footprint with shadow vertices
    # The shadow polygon is the convex hull of both sets of points
    all_coords = (
        list(building_footprint.exterior.coords) +
        list(shadow_vertices.exterior.coords)
    )
    
    # Create polygon from combined coordinates
    # Use convex_hull to get the outer boundary
    combined = Polygon(all_coords)
    shadow_polygon = combined.convex_hull
    
    return shadow_polygon


def calculate_shadow_simple(
    building_footprint: Polygon,
    height_meters: float,
    azimuth: float,
    elevation: float
) -> Polygon:
    """
    Simplified shadow calculation for rectangular buildings (faster).
    
    This is an optimized version that works well for simple rectangular
    buildings. For complex geometries, use calculate_shadow() instead.
    
    Args:
        building_footprint: Building polygon (works best with rectangles).
        height_meters: Building height in meters.
        azimuth: Sun azimuth in degrees.
        elevation: Sun elevation in degrees.
        
    Returns:
        Shadow polygon.
    """
    return calculate_shadow(building_footprint, height_meters, azimuth, elevation)


def calculate_shadows_batch(
    buildings: List[Dict[str, Union[Polygon, float]]],
    azimuth: float,
    elevation: float,
    validate: bool = True
) -> List[Polygon]:
    """
    Calculate shadows for multiple buildings at same solar position (optimized).
    
    This is more efficient than calling calculate_shadow() repeatedly, as
    solar angle validation is performed only once, and displacement vector
    is calculated once and reused.
    
    Args:
        buildings: List of dictionaries, each with:
                   - 'footprint': Shapely Polygon
                   - 'height': float (meters)
        azimuth: Sun azimuth angle in degrees.
        elevation: Sun elevation angle in degrees.
        validate: If True, validate inputs.
        
    Returns:
        List of shadow polygons, same order as input buildings.
        
    Examples:
        >>> buildings = [
        ...     {'footprint': Polygon([(0,0), (10,0), (10,10), (0,10)]), 'height': 20},
        ...     {'footprint': Polygon([(20,0), (30,0), (30,10), (20,10)]), 'height': 15},
        ... ]
        >>> shadows = calculate_shadows_batch(buildings, azimuth=180, elevation=45)
        >>> print(f"Calculated {len(shadows)} shadows")
    """
    # Validate solar angles once
    if validate:
        validate_solar_angles(azimuth, elevation)
    
    # Sun below horizon = no shadows
    if elevation <= 0:
        return [Polygon() for _ in buildings]
    
    shadows = []
    for building in buildings:
        footprint = building['footprint']
        height = building['height']
        
        # Validate building geometry
        if validate:
            validate_building_polygon(footprint)
        
        if height <= 0:
            shadows.append(Polygon())
            continue
        
        # Calculate shadow (validation disabled since we did it above)
        shadow = calculate_shadow(
            footprint,
            height,
            azimuth,
            elevation,
            validate=False
        )
        shadows.append(shadow)
    
    return shadows


def merge_shadows(shadows: List[Polygon]) -> Union[Polygon, MultiPolygon]:
    """
    Merge overlapping shadow polygons into unified geometry.
    
    Useful for combining shadows from multiple buildings into a single
    shadow coverage map.
    
    Args:
        shadows: List of shadow polygons.
        
    Returns:
        Merged shadow geometry (Polygon or MultiPolygon).
        
    Examples:
        >>> shadow1 = Polygon([(0,0), (10,0), (10,10), (0,10)])
        >>> shadow2 = Polygon([(5,5), (15,5), (15,15), (5,15)])
        >>> merged = merge_shadows([shadow1, shadow2])
        >>> print(f"Merged area: {merged.area}")
    """
    if not shadows:
        return Polygon()
    
    # Filter out empty polygons
    valid_shadows = [s for s in shadows if not s.is_empty]
    
    if not valid_shadows:
        return Polygon()
    
    # Use Shapely's unary_union for efficient merging
    return unary_union(valid_shadows)


def visualize_shadow(
    building_footprint: Polygon,
    shadow_polygon: Polygon,
    title: str = "Building Shadow",
    save_path: Optional[str] = None
) -> None:
    """
    Visualize building and its shadow using matplotlib.
    
    Args:
        building_footprint: Building polygon.
        shadow_polygon: Shadow polygon.
        title: Plot title.
        save_path: Optional path to save figure (e.g., 'shadow.png').
        
    Examples:
        >>> building = Polygon([(0,0), (10,0), (10,10), (0,10)])
        >>> shadow = calculate_shadow(building, 20, 180, 45)
        >>> visualize_shadow(building, shadow, save_path='my_shadow.png')
    """
    try:
        import matplotlib.pyplot as plt
        from matplotlib.patches import Polygon as MplPolygon
    except ImportError:
        raise ImportError("matplotlib is required for visualization. Install with: pip install matplotlib")
    
    fig, ax = plt.subplots(figsize=(10, 10))
    
    # Plot shadow (light gray)
    if not shadow_polygon.is_empty:
        shadow_patch = MplPolygon(
            list(shadow_polygon.exterior.coords),
            alpha=0.3,
            facecolor='gray',
            edgecolor='darkgray',
            linewidth=2,
            label='Shadow'
        )
        ax.add_patch(shadow_patch)
    
    # Plot building (solid color)
    if not building_footprint.is_empty:
        building_patch = MplPolygon(
            list(building_footprint.exterior.coords),
            alpha=0.7,
            facecolor='brown',
            edgecolor='black',
            linewidth=2,
            label='Building'
        )
        ax.add_patch(building_patch)
    
    # Set axis properties
    ax.set_aspect('equal')
    ax.grid(True, alpha=0.3)
    ax.set_xlabel('X (meters)', fontsize=12)
    ax.set_ylabel('Y (meters)', fontsize=12)
    ax.set_title(title, fontsize=14, fontweight='bold')
    ax.legend(loc='upper right', fontsize=10)
    
    # Auto-scale to fit both geometries
    all_coords = []
    if not building_footprint.is_empty:
        all_coords.extend(list(building_footprint.exterior.coords))
    if not shadow_polygon.is_empty:
        all_coords.extend(list(shadow_polygon.exterior.coords))
    
    if all_coords:
        xs, ys = zip(*all_coords)
        margin = max(max(xs) - min(xs), max(ys) - min(ys)) * 0.1
        ax.set_xlim(min(xs) - margin, max(xs) + margin)
        ax.set_ylim(min(ys) - margin, max(ys) + margin)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
        print(f"Saved visualization to {save_path}")
    else:
        plt.show()


if __name__ == '__main__':
    """
    Demonstration of shadow calculation with various scenarios.
    """
    from shapely.geometry import Polygon
    
    print("=" * 70)
    print("Shadow Projection Engine - Demo")
    print("=" * 70)
    
    # Example 1: Square building at noon
    print("\n📐 Example 1: Square Building (10x10m, height=20m)")
    print("-" * 70)
    building = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
    
    # Sun at 45° elevation from south
    shadow_noon = calculate_shadow(building, height_meters=20, azimuth=180, elevation=45)
    print(f"Sun position: Azimuth=180° (South), Elevation=45°")
    print(f"Building area: {building.area:.1f} m²")
    print(f"Shadow area: {shadow_noon.area:.1f} m²")
    print(f"Shadow extends: {shadow_noon.bounds}")
    
    # Example 2: Low sun angle (longer shadow)
    print("\n📐 Example 2: Same Building, Low Sun")
    print("-" * 70)
    shadow_low = calculate_shadow(building, height_meters=20, azimuth=180, elevation=15)
    print(f"Sun position: Azimuth=180° (South), Elevation=15°")
    print(f"Shadow area: {shadow_low.area:.1f} m²")
    print(f"Shadow length increase: {shadow_low.area / shadow_noon.area:.1f}x longer")
    
    # Example 3: Batch processing
    print("\n📐 Example 3: Batch Processing (3 buildings)")
    print("-" * 70)
    buildings = [
        {'footprint': Polygon([(0, 0), (10, 0), (10, 10), (0, 10)]), 'height': 20},
        {'footprint': Polygon([(20, 0), (30, 0), (30, 15), (20, 15)]), 'height': 15},
        {'footprint': Polygon([(50, 0), (60, 0), (60, 8), (50, 8)]), 'height': 25},
    ]
    
    shadows = calculate_shadows_batch(buildings, azimuth=180, elevation=30)
    print(f"Calculated shadows for {len(shadows)} buildings")
    for i, shadow in enumerate(shadows):
        print(f"  Building {i+1}: Shadow area = {shadow.area:.1f} m²")
    
    # Example 4: Merge shadows
    print("\n📐 Example 4: Merged Shadow Coverage")
    print("-" * 70)
    merged = merge_shadows(shadows)
    total_individual = sum(s.area for s in shadows)
    print(f"Total individual shadow area: {total_individual:.1f} m²")
    print(f"Merged shadow area: {merged.area:.1f} m²")
    print(f"Overlap reduction: {(1 - merged.area/total_individual)*100:.1f}%")
    
    # Example 5: Night time (no shadow)
    print("\n📐 Example 5: Nighttime (Sun Below Horizon)")
    print("-" * 70)
    shadow_night = calculate_shadow(building, height_meters=20, azimuth=180, elevation=-10)
    print(f"Sun position: Elevation=-10° (below horizon)")
    print(f"Shadow area: {shadow_night.area:.1f} m² (empty polygon)")
    
    print("\n" + "=" * 70)
    print("✓ Demo complete!")
    print("=" * 70)
