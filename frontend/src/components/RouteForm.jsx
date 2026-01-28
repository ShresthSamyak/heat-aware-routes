import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { MapPin, Clock } from 'lucide-react';

const RouteForm = ({ onSubmit, loading }) => {
    const { t } = useTranslation();
    const [formData, setFormData] = useState({
        startLat: '12.9716',
        startLon: '77.5946',
        endLat: '12.9352',
        endLon: '77.6245',
        departureTime: new Date().toISOString().slice(0, 16), // YYYY-MM-DDTHH:mm
    });

    const handleChange = (e) => {
        setFormData({
            ...formData,
            [e.target.name]: e.target.value
        });
    };

    const handleSubmit = (e) => {
        e.preventDefault();

        // Convert to API format with timezone
        const payload = {
            start_lat: parseFloat(formData.startLat),
            start_lon: parseFloat(formData.startLon),
            end_lat: parseFloat(formData.endLat),
            end_lon: parseFloat(formData.endLon),
            departure_time: new Date(formData.departureTime).toISOString(),
            preference: 'coolest'
        };

        onSubmit(payload);
    };

    const setCurrentLocation = async (field) => {
        if ('geolocation' in navigator) {
            navigator.geolocation.getCurrentPosition(
                (position) => {
                    setFormData({
                        ...formData,
                        [`${field}Lat`]: position.coords.latitude.toFixed(4),
                        [`${field}Lon`]: position.coords.longitude.toFixed(4)
                    });
                },
                (error) => {
                    console.error('Geolocation error:', error);
                    alert(t('error.geolocationFailed'));
                }
            );
        }
    };

    return (
        <div className="bg-white rounded-lg shadow-lg p-6">
            <h2 className="text-xl font-bold text-gray-900 mb-6">{t('form.title')}</h2>

            <form onSubmit={handleSubmit} className="space-y-6">
                {/* Start Location */}
                <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                        <MapPin className="inline h-4 w-4 mr-1 text-green-600" />
                        {t('form.startLocation')}
                    </label>
                    <div className="grid grid-cols-2 gap-3">
                        <input
                            type="number"
                            name="startLat"
                            value={formData.startLat}
                            onChange={handleChange}
                            step="0.0001"
                            placeholder={t('form.latitude')}
                            className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                            required
                        />
                        <input
                            type="number"
                            name="startLon"
                            value={formData.startLon}
                            onChange={handleChange}
                            step="0.0001"
                            placeholder={t('form.longitude')}
                            className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                            required
                        />
                    </div>
                    <button
                        type="button"
                        onClick={() => setCurrentLocation('start')}
                        className="mt-2 text-xs text-blue-600 hover:text-blue-800 font-medium"
                    >
                        {t('form.useCurrentLocation')}
                    </button>
                </div>

                {/* End Location */}
                <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                        <MapPin className="inline h-4 w-4 mr-1 text-red-600" />
                        {t('form.endLocation')}
                    </label>
                    <div className="grid grid-cols-2 gap-3">
                        <input
                            type="number"
                            name="endLat"
                            value={formData.endLat}
                            onChange={handleChange}
                            step="0.0001"
                            placeholder={t('form.latitude')}
                            className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                            required
                        />
                        <input
                            type="number"
                            name="endLon"
                            value={formData.endLon}
                            onChange={handleChange}
                            step="0.0001"
                            placeholder={t('form.longitude')}
                            className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                            required
                        />
                    </div>
                    <button
                        type="button"
                        onClick={() => setCurrentLocation('end')}
                        className="mt-2 text-xs text-blue-600 hover:text-blue-800 font-medium"
                    >
                        {t('form.useCurrentLocation')}
                    </button>
                </div>

                {/* Departure Time */}
                <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                        <Clock className="inline h-4 w-4 mr-1 text-gray-600" />
                        {t('form.departureTime')}
                    </label>
                    <input
                        type="datetime-local"
                        name="departureTime"
                        value={formData.departureTime}
                        onChange={handleChange}
                        className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                        required
                    />
                </div>

                {/* Submit Button */}
                <button
                    type="submit"
                    disabled={loading}
                    className="w-full bg-gradient-to-r from-blue-600 to-green-600 text-white py-3 px-4 rounded-lg font-medium shadow-lg hover:from-blue-700 hover:to-green-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200"
                >
                    {loading ? t('form.findingRoutes') : t('form.findRoute')}
                </button>
            </form>

            {/* Quick Info */}
            <div className="mt-6 pt-6 border-t border-gray-200">
                <p className="text-xs text-gray-500">
                    {t('form.quickInfo')}
                </p>
            </div>
        </div>
    );
};

export default RouteForm;
