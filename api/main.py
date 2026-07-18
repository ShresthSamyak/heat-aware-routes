"""
CoolRoute FastAPI Application
==============================

Production-ready FastAPI backend for heat-aware routing.

Features:
- POST /route - Calculate and compare routes
- GET /health - Health check
- Comprehensive error handling
- Request validation
- CORS support
- Optional Redis caching
"""

import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

import psycopg2
from psycopg2 import pool
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn

from api.models import (
    RouteRequest,
    RouteComparison,
    RouteMetrics,
    RouteGeometry,
    ErrorResponse,
    HealthResponse
)
from api.valhalla_client import ValhallaClient, HeatAwareRouter

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global state
app_state = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle (startup/shutdown)."""
    # Startup
    logger.info("Starting CoolRoute API...")
    
    # Initialize database connection pool
    try:
        app_state['db_pool'] = psycopg2.pool.ThreadedConnectionPool(
            minconn=2,
            maxconn=10,
            host=os.getenv('DB_HOST', 'localhost'),
            port=int(os.getenv('DB_PORT', 5432)),
            database=os.getenv('DB_NAME', 'coolroute_db'),
            user=os.getenv('DB_USER', 'coolroute'),
            password=os.getenv('DB_PASSWORD', '')
        )
        logger.info("Database connection pool created")
    except Exception as e:
        logger.error(f"Failed to create database pool: {e}")
        app_state['db_pool'] = None
    
    # Initialize Valhalla client
    valhalla_url = os.getenv('VALHALLA_URL', 'http://localhost:8002')
    app_state['valhalla_client'] = ValhallaClient(valhalla_url)
    
    if app_state['valhalla_client'].health_check():
        logger.info(f"Connected to Valhalla at {valhalla_url}")
    else:
        logger.warning(f"Valhalla not reachable at {valhalla_url}")
    
    yield
    
    # Shutdown
    logger.info("Shutting down CoolRoute API...")
    if app_state.get('db_pool'):
        app_state['db_pool'].closeall()
        logger.info("Database connections closed")


# Create FastAPI app
app = FastAPI(
    title="CoolRoute API",
    description="Heat-aware routing API for finding shaded routes",
    version="1.0.0",
    lifespan=lifespan
)

# CORS Configuration - CRITICAL for frontend connectivity
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "*"  # Fallback - remove in production
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=3600,
)


# Exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=exc.detail if isinstance(exc.detail, str) else "HTTP Error",
            message=str(exc.detail),
            timestamp=datetime.utcnow()
        ).model_dump(mode='json')  # CRITICAL: mode='json' to serialize datetime
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions."""
    logger.exception(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            error="InternalServerError",
            message="An unexpected error occurred",
            details={"type": type(exc).__name__} if not isinstance(exc, HTTPException) else None,
            timestamp=datetime.utcnow()
        ).model_dump(mode='json')  # CRITICAL: mode='json' to serialize datetime
    )


# Routes
@app.get("/", tags=["Root"])
async def root():
    """Root endpoint."""
    return {
        "name": "CoolRoute API",
        "version": "1.0.0",
        "endpoints": {
            "route": "POST /route",
            "health": "GET /health"
        }
    }


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """Health check endpoint."""
    # Check Valhalla
    valhalla_ok = app_state.get('valhalla_client', None) is not None
    if valhalla_ok:
        valhalla_ok = app_state['valhalla_client'].health_check()
    
    # Check database
    db_ok = False
    if app_state.get('db_pool'):
        try:
            conn = app_state['db_pool'].getconn()
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.close()
            app_state['db_pool'].putconn(conn)
            db_ok = True
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
    
    status_str = "healthy" if (valhalla_ok and db_ok) else "degraded"
    
    return HealthResponse(
        status=status_str,
        version="1.0.0",
        valhalla_connected=valhalla_ok,
        database_connected=db_ok,
        timestamp=datetime.utcnow()
    )


@app.post("/route", response_model=RouteComparison, tags=["Routing"])
async def calculate_route(request: RouteRequest, response: JSONResponse = None):
    """
    Calculate and compare fastest vs cool route.
    
    Returns route geometries, metrics, and comparison data.
    """
    # CRITICAL: Manual CORSheaders as workaround
    # (FastAPI middleware not working properly)
    if response:
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "POST, GET, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "*"
    
    logger.info(f"Route request: {request.start_lat},{request.start_lon} → "
               f"{request.end_lat},{request.end_lon} at {request.departure_time}")
    
    # Validate Valhalla availability
    if not app_state.get('valhalla_client'):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Valhalla routing service not available"
        )
    
    if not app_state['valhalla_client'].health_check():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Valhalla routing service not responding"
        )
    
    try:
        # Get database connection
        db_conn = None
        if app_state.get('db_pool'):
            db_conn = app_state['db_pool'].getconn()
        
        # Create heat-aware router
        router = HeatAwareRouter(
            app_state['valhalla_client'],
            db_conn
        )
        
        # Calculate both routes
        fastest_geom, cool_geom = router.compare_routes(
            request.start_lat,
            request.start_lon,
            request.end_lat,
            request.end_lon,
            request.departure_time
        )
        
        # Build metrics
        fastest_metrics = RouteMetrics(
            total_distance_meters=fastest_geom['properties']['distance'],
            total_duration_seconds=fastest_geom['properties']['duration'],
            average_shadow_coverage=fastest_geom['properties']['shadow_coverage'],
            total_shadow_meters=(
                fastest_geom['properties']['distance'] *
                fastest_geom['properties']['shadow_coverage'] / 100
            ),
            num_segments=fastest_geom['properties'].get('maneuvers', 1)
        )
        
        cool_metrics = RouteMetrics(
            total_distance_meters=cool_geom['properties']['distance'],
            total_duration_seconds=cool_geom['properties']['duration'],
            average_shadow_coverage=cool_geom['properties']['shadow_coverage'],
            total_shadow_meters=(
                cool_geom['properties']['distance'] *
                cool_geom['properties']['shadow_coverage'] / 100
            ),
            num_segments=cool_geom['properties'].get('maneuvers', 1)
        )
        
        # Calculate comparison metrics
        extra_time = (cool_metrics.total_duration_seconds - 
                     fastest_metrics.total_duration_seconds)
        extra_distance = (cool_metrics.total_distance_meters - 
                         fastest_metrics.total_distance_meters)
        
        # Generate recommendation
        if extra_time <= 60:  # Less than 1 minute extra
            recommendation = "Cool route recommended - minimal extra time for significantly more shade"
        elif extra_time <= 300:  # Less than 5 minutes
            recommendation = f"Cool route is {extra_time/60:.1f} min longer but {cool_metrics.average_shadow_coverage:.0f}% shaded"
        else:
            recommendation = f"Fastest route may be better - {extra_time/60:.1f} min time savings"
        
        # Build response
        response = RouteComparison(
            fastest_route=RouteGeometry(**fastest_geom),
            fastest_metrics=fastest_metrics,
            cool_route=RouteGeometry(**cool_geom),
            cool_metrics=cool_metrics,
            shade_percentage=cool_metrics.average_shadow_coverage,
            extra_time_minutes=extra_time / 60,
            extra_distance_meters=extra_distance,
            recommendation=recommendation
        )
        
        # Return connection to pool
        if db_conn and app_state.get('db_pool'):
            app_state['db_pool'].putconn(db_conn)
        
        return response
    
    except Exception as e:
        logger.exception(f"Route calculation failed: {e}")
        
        # Return connection on error
        if db_conn and app_state.get('db_pool'):
            app_state['db_pool'].putconn(db_conn)
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Route calculation failed: {str(e)}"
        )


if __name__ == "__main__":
    # Run with uvicorn
    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,  # Development only
        log_level="info"
    )
