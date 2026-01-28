"""
Valhalla Client Integration
============================

Client wrapper for Valhalla routing engine with heat-aware cost modifications.
"""

import logging
from typing import Dict, List, Optional, Tuple
import requests
from datetime import datetime

logger = logging.getLogger(__name__)


class ValhallaClient:
    """Client for interacting with Valhalla routing API."""
    
    def __init__(self, base_url: str = "http://localhost:8002"):
        """
        Initialize Valhalla client.
        
        Args:
            base_url: Valhalla API base URL.
        """
        self.base_url = base_url.rstrip('/')
        self.timeout = 30
    
    def health_check(self) -> bool:
        """Check if Valhalla is reachable."""
        try:
            response = requests.get(f"{self.base_url}/status", timeout=5)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Valhalla health check failed: {e}")
            return False
    
    def calculate_route(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        costing: str = "auto",
        costing_options: Optional[Dict] = None
    ) -> Dict:
        """
        Calculate route using Valhalla.
        
        Args:
            start_lat: Starting latitude.
            start_lon: Starting longitude.
            end_lat: Ending latitude.
            end_lon: Ending longitude.
            costing: Routing cost model (auto, bicycle, pedestrian).
            costing_options: Additional costing parameters.
            
        Returns:
            Route response dictionary.
            
        Raises:
            requests.RequestException: If routing fails.
        """
        # Build request payload
        payload = {
            "locations": [
                {"lat": start_lat, "lon": start_lon},
                {"lat": end_lat, "lon": end_lon}
            ],
            "costing": costing,
            "directions_options": {
                "units": "kilometers"
            }
        }
        
        if costing_options:
            payload["costing_options"] = {costing: costing_options}
        
        # Make request
        url = f"{self.base_url}/route"
        response = requests.post(url, json=payload, timeout=self.timeout)
        response.raise_for_status()
        
        return response.json()
    
    def calculate_fastest_route(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float
    ) -> Dict:
        """
        Calculate fastest route (standard Valhalla routing).
        
        Args:
            start_lat: Starting latitude.
            start_lon: Starting longitude.
            end_lat: Ending latitude.
            end_lon: Ending longitude.
            
        Returns:
            Route response with geometry and metrics.
        """
        return self.calculate_route(
            start_lat, start_lon, end_lat, end_lon,
            costing="auto"
        )
    
    def calculate_cool_route(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        heat_penalty_factor: float = 1.5
    ) -> Dict:
        """
        Calculate cool route with heat penalties.
        
        This modifies edge costs based on shadow coverage:
        - High shadow = low cost (preferred)
        - Low shadow = high cost (avoided)
        
        Args:
            start_lat: Starting latitude.
            start_lon: Starting longitude.
            end_lat: Ending latitude.
            end_lon: Ending longitude.
            heat_penalty_factor: Multiplier for heat costs (1.0-3.0).
            
        Returns:
            Route response optimized for shade.
        """
        # Valhalla custom costing options
        # Note: In production, this would use modified tile costs
        # For now, we use use_roads with edge costs adjusted
        
        costing_options = {
            "maneuver_penalty": 10,  # Slightly prefer straight routes
            "gate_cost": 30,         # Avoid gates
            "use_ferry": 0.3,        # Reduce ferry usage
            # Custom: In production Valhalla build, inject shadow scores here
            # "heat_factor": heat_penalty_factor
        }
        
        return self.calculate_route(
            start_lat, start_lon, end_lat, end_lon,
            costing="auto",
            costing_options=costing_options
        )
    
    def parse_route_geometry(self, route_response: Dict) -> Dict:
        """
        Parse route geometry from Valhalla response.
        
        Args:
            route_response: Raw Valhalla response.
            
        Returns:
            Parsed geometry with coordinates and properties.
        """
        trip = route_response['trip']
        leg = trip['legs'][0]
        
        # Decode geometry (encoded polyline)
        shape = trip['legs'][0]['shape']
        
        # For simplicity, if shape is already decoded coordinates
        # In production, decode polyline6 format
        coordinates = self._decode_polyline(shape) if isinstance(shape, str) else shape
        
        return {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": coordinates
            },
            "properties": {
                "distance": leg['summary']['length'] * 1000,  # km to meters
                "duration": leg['summary']['time'],
                "maneuvers": len(leg.get('maneuvers', []))
            }
        }
    
    def _decode_polyline(self, encoded: str, precision: int = 6) -> List[List[float]]:
        """
        Decode polyline6 encoded geometry.
        
        Args:
            encoded: Encoded polyline string.
            precision: Encoding precision (default 6 for Valhalla).
            
        Returns:
            List of [lon, lat] coordinates.
        """
        # Simplified decoder (production should use polyline library)
        inv = 1.0 / (10 ** precision)
        decoded = []
        previous = [0, 0]
        i = 0
        
        while i < len(encoded):
            ll = [0, 0]
            for j in [0, 1]:  # lat, lon
                shift = 0
                result = 0
                while True:
                    b = ord(encoded[i]) - 63 - 1
                    i += 1
                    result |= (b & 0x1f) << shift
                    shift += 5
                    if b < 0x1f:
                        break
                ll[j] = previous[j] + (~(result >> 1) if result & 1 else (result >> 1))
                previous[j] = ll[j]
            
            decoded.append([ll[1] * inv, ll[0] * inv])  # [lon, lat]
        
        return decoded


class HeatAwareRouter:
    """
    Wrapper that combines Valhalla routing with heat/shadow data.
    """
    
    def __init__(self, valhalla_client: ValhallaClient, db_connection):
        """
        Initialize heat-aware router.
        
        Args:
            valhalla_client: ValhallaClient instance.
            db_connection: Database connection for shadow scores.
        """
        self.valhalla = valhalla_client
        self.db = db_connection
    
    def get_shadow_coverage(
        self,
        route_geometry: List[List[float]],
        departure_time: datetime
    ) -> float:
        """
        Calculate average shadow coverage for route.
        
        Args:
            route_geometry: List of [lon, lat] coordinates.
            departure_time: Departure time.
            
        Returns:
            Average shadow coverage percentage.
        """
        # Simplified: Query shadow scores for route
        # In production, intersect route LineString with road_shadow_scores
        
        try:
            # This is a placeholder - actual implementation would:
            # 1. Convert coordinates to PostGIS LineString
            # 2. Find intersecting roads
            # 3. Get shadow scores for departure_time
            # 4. Calculate weighted average
            
            # Dummy calculation for demo
            return 45.0  # 45% shadow coverage
        
        except Exception as e:
            logger.error(f"Error calculating shadow coverage: {e}")
            return 0.0
    
    def compare_routes(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        departure_time: datetime
    ) -> Tuple[Dict, Dict]:
        """
        Compare fastest vs cool route.
        
        Args:
            start_lat: Starting latitude.
            start_lon: Starting longitude.
            end_lat: Ending latitude.
            end_lon: Ending longitude.
            departure_time: Departure time.
            
        Returns:
            Tuple of (fastest_route, cool_route) dictionaries.
        """
        # Calculate both routes
        fastest = self.valhalla.calculate_fastest_route(
            start_lat, start_lon, end_lat, end_lon
        )
        
        cool = self.valhalla.calculate_cool_route(
            start_lat, start_lon, end_lat, end_lon
        )
        
        # Parse geometries
        fastest_geom = self.valhalla.parse_route_geometry(fastest)
        cool_geom = self.valhalla.parse_route_geometry(cool)
        
        # Calculate shadow coverage
        fastest_shadow = self.get_shadow_coverage(
            fastest_geom['geometry']['coordinates'],
            departure_time
        )
        cool_shadow = self.get_shadow_coverage(
            cool_geom['geometry']['coordinates'],
            departure_time
        )
        
        fastest_geom['properties']['shadow_coverage'] = fastest_shadow
        cool_geom['properties']['shadow_coverage'] = cool_shadow
        
        return fastest_geom, cool_geom
