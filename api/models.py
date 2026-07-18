"""
CoolRoute API - Request/Response Models
========================================

Pydantic models for request validation and response serialization.
"""

from datetime import datetime
from typing import List, Dict, Optional, Any
from enum import Enum

from pydantic import BaseModel, Field, field_validator, ConfigDict
from geojson_pydantic import Feature, FeatureCollection, LineString, Point


class RoutePreference(str, Enum):
    """Route optimization preference."""
    FASTEST = "fastest"
    COOLEST = "coolest"
    BALANCED = "balanced"


class RouteRequest(BaseModel):
    """Request model for route calculation."""
    
    start_lat: float = Field(
        ...,
        ge=-90,
        le=90,
        description="Starting latitude",
        examples=[12.9716]
    )
    start_lon: float = Field(
        ...,
        ge=-180,
        le=180,
        description="Starting longitude",
        examples=[77.5946]
    )
    end_lat: float = Field(
        ...,
        ge=-90,
        le=90,
        description="Ending latitude",
        examples=[12.9352]
    )
    end_lon: float = Field(
        ...,
        ge=-180,
        le=180,
        description="Ending longitude",
        examples=[77.6245]
    )
    departure_time: datetime = Field(
        ...,
        description="Departure time (timezone-aware)",
        examples=["2026-01-27T14:00:00+05:30"]
    )
    preference: RoutePreference = Field(
        default=RoutePreference.COOLEST,
        description="Route optimization preference"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "start_lat": 12.9716,
                "start_lon": 77.5946,
                "end_lat": 12.9352,
                "end_lon": 77.6245,
                "departure_time": "2026-01-27T14:00:00+05:30",
                "preference": "coolest"
            }
        }
    )
    
    @field_validator('departure_time')
    @classmethod
    def validate_timezone(cls, v: datetime) -> datetime:
        """Ensure datetime is timezone-aware."""
        if v.tzinfo is None:
            raise ValueError("departure_time must be timezone-aware")
        return v


class RouteSegment(BaseModel):
    """Individual segment of a route."""
    
    distance_meters: float = Field(..., description="Segment distance in meters")
    duration_seconds: float = Field(..., description="Segment duration in seconds")
    shadow_coverage_percent: Optional[float] = Field(
        None,
        ge=0,
        le=100,
        description="Shadow coverage percentage"
    )
    instruction: Optional[str] = Field(None, description="Turn-by-turn instruction")


class RouteMetrics(BaseModel):
    """Route performance metrics."""
    
    total_distance_meters: float = Field(..., description="Total route distance")
    total_duration_seconds: float = Field(..., description="Total travel time")
    average_shadow_coverage: float = Field(
        ...,
        ge=0,
        le=100,
        description="Average shadow coverage %"
    )
    total_shadow_meters: float = Field(..., description="Total shaded distance")
    num_segments: int = Field(..., description="Number of route segments")


class RouteGeometry(BaseModel):
    """Route geometry in GeoJSON format."""
    
    type: str = Field(default="Feature", description="GeoJSON type")
    geometry: Dict[str, Any] = Field(..., description="LineString geometry")
    properties: Dict[str, Any] = Field(default_factory=dict, description="Route properties")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[77.5946, 12.9716], [77.6245, 12.9352]]
                },
                "properties": {
                    "distance": 5230.5,
                    "duration": 720.0,
                    "shadow_coverage": 45.2
                }
            }
        }
    )


class RouteComparison(BaseModel):
    """Comparison between fastest and coolest routes."""
    
    fastest_route: RouteGeometry = Field(..., description="Fastest route geometry")
    fastest_metrics: RouteMetrics = Field(..., description="Fastest route metrics")
    
    cool_route: RouteGeometry = Field(..., description="Cool route geometry")
    cool_metrics: RouteMetrics = Field(..., description="Cool route metrics")
    
    shade_percentage: float = Field(
        ...,
        ge=0,
        le=100,
        description="Shadow coverage on cool route"
    )
    extra_time_minutes: float = Field(
        ...,
        ge=0,
        description="Extra time for cool route vs fastest"
    )
    extra_distance_meters: float = Field(
        ...,
        description="Extra distance for cool route"
    )
    recommendation: str = Field(
        ...,
        description="Which route is recommended and why"
    )


class ErrorResponse(BaseModel):
    """Standard error response."""
    
    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Error message")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    model_config = ConfigDict(json_encoders={datetime: lambda v: v.isoformat()})


class HealthResponse(BaseModel):
    """Health check response."""
    
    status: str = Field(..., description="Service status")
    version: str = Field(..., description="API version")
    valhalla_connected: bool = Field(..., description="Valhalla connectivity")
    database_connected: bool = Field(..., description="Database connectivity")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    model_config = ConfigDict(json_encoders={datetime: lambda v: v.isoformat()})
