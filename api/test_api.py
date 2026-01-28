"""
Tests for CoolRoute API
========================

Comprehensive tests for API endpoints and functionality.

Run with: pytest api/test_api.py -v
"""

import pytest
from datetime import datetime
import pytz
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch

from api.main import app
from api.models import RouteRequest


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def sample_route_request():
    """Sample route request for testing."""
    return {
        "start_lat": 12.9716,
        "start_lon": 77.5946,
        "end_lat": 12.9352,
        "end_lon": 77.6245,
        "departure_time": "2026-01-27T14:00:00+05:30",
        "preference": "coolest"
    }


class TestHealthEndpoint:
    """Tests for health check endpoint."""
    
    def test_health_returns_200(self, client):
        """Test health endpoint returns 200."""
        response = client.get("/health")
        assert response.status_code == 200
    
    def test_health_response_structure(self, client):
        """Test health response has correct structure."""
        response = client.get("/health")
        data = response.json()
        
        assert "status" in data
        assert "version" in data
        assert "valhalla_connected" in data
        assert "database_connected" in data
        assert "timestamp" in data
    
    def test_health_status_values(self, client):
        """Test health status is either healthy or degraded."""
        response = client.get("/health")
        data = response.json()
        
        assert data["status"] in ["healthy", "degraded"]


class TestRouteEndpoint:
    """Tests for route calculation endpoint."""
    
    def test_route_endpoint_exists(self, client):
        """Test route endpoint is accessible."""
        # Will fail validation but endpoint exists
        response = client.post("/route", json={})
        assert response.status_code in [422, 503]  # Validation error or service unavailable
    
    def test_route_validation_rejects_missing_fields(self, client):
        """Test request validation rejects missing required fields."""
        response = client.post("/route", json={})
        assert response.status_code == 422
        
        error = response.json()
        assert "detail" in error
    
    def test_route_validation_rejects_invalid_coordinates(self, client, sample_route_request):
        """Test validation rejects invalid coordinates."""
        # Invalid latitude
        invalid_request = sample_route_request.copy()
        invalid_request["start_lat"] = 91.0  # > 90
        
        response = client.post("/route", json=invalid_request)
        assert response.status_code == 422
    
    def test_route_validation_rejects_invalid_longitude(self, client, sample_route_request):
        """Test validation rejects invalid longitude."""
        invalid_request = sample_route_request.copy()
        invalid_request["start_lon"] = 181.0  # > 180
        
        response = client.post("/route", json=invalid_request)
        assert response.status_code == 422
    
    def test_route_validation_accepts_valid_request(self, client, sample_route_request):
        """Test validation accepts valid request."""
        # Will fail if Valhalla not available, but passes validation
        response = client.post("/route", json=sample_route_request)
        assert response.status_code in [200, 503]  # Success or service unavailable
    
    @patch('api.main.app_state')
    def test_route_returns_503_when_valhalla_unavailable(
        self, mock_state, client, sample_route_request
    ):
        """Test 503 when Valhalla is unavailable."""
        mock_state.get.return_value = None
        
        response = client.post("/route", json=sample_route_request)
        assert response.status_code == 503
        
        error = response.json()
        assert "valhalla" in error["message"].lower()
    
    def test_route_response_structure(self, client, sample_route_request):
        """Test successful route response has correct structure."""
        response = client.post("/route", json=sample_route_request)
        
        if response.status_code == 200:  # Only if Valhalla available
            data = response.json()
            
            # Check top-level fields
            assert "fastest_route" in data
            assert "fastest_metrics" in data
            assert "cool_route" in data
            assert "cool_metrics" in data
            assert "shade_percentage" in data
            assert "extra_time_minutes" in data
            assert "extra_distance_meters" in data
            assert "recommendation" in data
            
            # Check route geometry structure
            assert data["fastest_route"]["type"] == "Feature"
            assert "geometry" in data["fastest_route"]
            assert "properties" in data["fastest_route"]
            
            # Check metrics structure
            assert "total_distance_meters" in data["fastest_metrics"]
            assert "total_duration_seconds" in data["fastest_metrics"]
            assert "average_shadow_coverage" in data["fastest_metrics"]


class TestRequestModels:
    """Tests for Pydantic request models."""
    
    def test_route_request_valid(self):
        """Test valid route request."""
        ist = pytz.timezone('Asia/Kolkata')
        request = RouteRequest(
            start_lat=12.9716,
            start_lon=77.5946,
            end_lat=12.9352,
            end_lon=77.6245,
            departure_time=datetime(2026, 1, 27, 14, 0, 0, tzinfo=ist)
        )
        
        assert request.start_lat == 12.9716
        assert request.start_lon == 77.5946
    
    def test_route_request_rejects_naive_datetime(self):
        """Test route request rejects timezone-naive datetime."""
        with pytest.raises(ValueError, match="timezone-aware"):
            RouteRequest(
                start_lat=12.9716,
                start_lon=77.5946,
                end_lat=12.9352,
                end_lon=77.6245,
                departure_time=datetime(2026, 1, 27, 14, 0, 0)  # No timezone
            )
    
    def test_route_request_validates_latitude_range(self):
        """Test latitude range validation."""
        ist = pytz.timezone('Asia/Kolkata')
        
        with pytest.raises(ValueError):
            RouteRequest(
                start_lat=91.0,  # Invalid
                start_lon=77.5946,
                end_lat=12.9352,
                end_lon=77.6245,
                departure_time=datetime(2026, 1, 27, 14, 0, 0, tzinfo=ist)
            )
    
    def test_route_request_validates_longitude_range(self):
        """Test longitude range validation."""
        ist = pytz.timezone('Asia/Kolkata')
        
        with pytest.raises(ValueError):
            RouteRequest(
                start_lat=12.9716,
                start_lon=181.0,  # Invalid
                end_lat=12.9352,
                end_lon=77.6245,
                departure_time=datetime(2026, 1, 27, 14, 0, 0, tzinfo=ist)
            )


class TestValhallaClient:
    """Tests for Valhalla client."""
    
    @patch('requests.get')
    def test_health_check_success(self, mock_get):
        """Test successful health check."""
        from api.valhalla_client import ValhallaClient
        
        mock_get.return_value.status_code = 200
        
        client = ValhallaClient()
        assert client.health_check() is True
    
    @patch('requests.get')
    def test_health_check_failure(self, mock_get):
        """Test failed health check."""
        from api.valhalla_client import ValhallaClient
        
        mock_get.side_effect = Exception("Connection refused")
        
        client = ValhallaClient()
        assert client.health_check() is False
    
    @patch('requests.post')
    def test_calculate_route_success(self, mock_post):
        """Test successful route calculation."""
        from api.valhalla_client import ValhallaClient
        
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "trip": {
                "legs": [{
                    "shape": [],
                    "summary": {
                        "length": 5.2,
                        "time": 720
                    }
                }]
            }
        }
        
        client = ValhallaClient()
        result = client.calculate_route(12.9716, 77.5946, 12.9352, 77.6245)
        
        assert "trip" in result
        assert mock_post.called


class TestRootEndpoint:
    """Tests for root endpoint."""
    
    def test_root_returns_200(self, client):
        """Test root endpoint returns 200."""
        response = client.get("/")
        assert response.status_code == 200
    
    def test_root_has_api_info(self, client):
        """Test root endpoint has API information."""
        response = client.get("/")
        data = response.json()
        
        assert "name" in data
        assert "version" in data
        assert "endpoints" in data


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
