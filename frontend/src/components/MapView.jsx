import React, { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';

const MapView = ({ routeData, loading }) => {
    const { t } = useTranslation();
    const mapContainer = useRef(null);
    const map = useRef(null);
    const [mapLoaded, setMapLoaded] = useState(false);

    // Initialize map
    useEffect(() => {
        if (map.current) return; // Initialize map only once

        map.current = new maplibregl.Map({
            container: mapContainer.current,
            style: 'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json', // Free basemap
            center: [77.5946, 12.9716], // Bengaluru
            zoom: 12,
            attributionControl: true
        });

        map.current.on('load', () => {
            setMapLoaded(true);
        });

        // Add navigation controls
        map.current.addControl(new maplibregl.NavigationControl(), 'top-right');

        return () => {
            if (map.current) {
                map.current.remove();
                map.current = null;
            }
        };
    }, []);

    // Update routes when data changes
    useEffect(() => {
        if (!mapLoaded || !routeData || !map.current) return;

        // Remove existing routes
        ['fastest-route', 'cool-route'].forEach(id => {
            if (map.current.getLayer(id)) {
                map.current.removeLayer(id);
            }
            if (map.current.getSource(id)) {
                map.current.removeSource(id);
            }
        });

        // Remove existing markers
        const markers = document.querySelectorAll('.maplibregl-marker');
        markers.forEach(marker => marker.remove());

        try {
            // Add fastest route (blue)
            if (routeData.fastest_route) {
                map.current.addSource('fastest-route', {
                    type: 'geojson',
                    data: routeData.fastest_route
                });

                map.current.addLayer({
                    id: 'fastest-route',
                    type: 'line',
                    source: 'fastest-route',
                    layout: {
                        'line-join': 'round',
                        'line-cap': 'round'
                    },
                    paint: {
                        'line-color': '#3b82f6',
                        'line-width': 4,
                        'line-opacity': 0.7
                    }
                });
            }

            // Add cool route (green)
            if (routeData.cool_route) {
                map.current.addSource('cool-route', {
                    type: 'geojson',
                    data: routeData.cool_route
                });

                map.current.addLayer({
                    id: 'cool-route',
                    type: 'line',
                    source: 'cool-route',
                    layout: {
                        'line-join': 'round',
                        'line-cap': 'round'
                    },
                    paint: {
                        'line-color': '#10b981',
                        'line-width': 5,
                        'line-opacity': 0.8
                    }
                });
            }

            // Add start marker (green)
            const startCoords = routeData.cool_route.geometry.coordinates[0];
            const startMarker = new maplibregl.Marker({ color: '#10b981' })
                .setLngLat(startCoords)
                .setPopup(new maplibregl.Popup().setHTML(`<strong>${t('map.startMarker')}</strong>`))
                .addTo(map.current);

            // Add end marker (red)
            const endCoords = routeData.cool_route.geometry.coordinates[
                routeData.cool_route.geometry.coordinates.length - 1
            ];
            const endMarker = new maplibregl.Marker({ color: '#ef4444' })
                .setLngLat(endCoords)
                .setPopup(new maplibregl.Popup().setHTML(`<strong>${t('map.endMarker')}</strong>`))
                .addTo(map.current);

            // Fit map to show both routes
            const bounds = new maplibregl.LngLatBounds();

            routeData.fastest_route.geometry.coordinates.forEach(coord => {
                bounds.extend(coord);
            });
            routeData.cool_route.geometry.coordinates.forEach(coord => {
                bounds.extend(coord);
            });

            map.current.fitBounds(bounds, {
                padding: { top: 50, bottom: 50, left: 50, right: 50 }
            });

        } catch (error) {
            console.error('Error rendering routes:', error);
        }
    }, [mapLoaded, routeData, t]);

    return (
        <div className="relative w-full h-full">
            <div ref={mapContainer} className="w-full h-full" />

            {/* Legend */}
            {routeData && (
                <div className="absolute top-4 left-4 bg-white rounded-lg shadow-lg p-4 z-10">
                    <h3 className="text-sm font-bold text-gray-900 mb-3">{t('map.legend')}</h3>
                    <div className="space-y-2">
                        <div className="flex items-center space-x-2">
                            <div className="h-3 w-8 bg-blue-500 rounded opacity-70"></div>
                            <span className="text-xs text-gray-700">{t('map.fastestRoute')}</span>
                        </div>
                        <div className="flex items-center space-x-2">
                            <div className="h-3 w-8 bg-green-500 rounded opacity-80"></div>
                            <span className="text-xs text-gray-700">{t('map.coolRoute')}</span>
                        </div>
                    </div>
                </div>
            )}

            {/* Loading State */}
            {loading && (
                <div className="absolute inset-0 bg-white bg-opacity-75 flex items-center justify-center">
                    <div className="text-center">
                        <div className="inline-block h-8 w-8 animate-spin rounded-full border-4 border-solid border-blue-600 border-r-transparent"></div>
                        <p className="mt-2 text-sm text-gray-600">{t('map.loading')}</p>
                    </div>
                </div>
            )}

            {/* Empty State */}
            {!routeData && !loading && mapLoaded && (
                <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
                    <div className="bg-white bg-opacity-90 rounded-lg p-6 text-center max-w-sm">
                        <p className="text-gray-600">
                            {t('map.emptyState')}
                        </p>
                    </div>
                </div>
            )}
        </div>
    );
};

export default MapView;
