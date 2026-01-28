import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { MapPin, Clock, Navigation, Sun, Loader2 } from 'lucide-react';
import MapView from './components/MapView';
import RouteForm from './components/RouteForm';
import RouteResults from './components/RouteResults';
import LanguageToggle from './components/LanguageToggle';
import { calculateRoute } from './services/api';

function App() {
    const { t } = useTranslation();
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState(null);
    const [routeData, setRouteData] = useState(null);

    const handleCalculateRoute = async (formData) => {
        setLoading(true);
        setError(null);
        setRouteData(null);

        try {
            const result = await calculateRoute(formData);
            setRouteData(result);
        } catch (err) {
            setError(err.message || 'Failed to calculate route');
            console.error('Route calculation error:', err);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen bg-gradient-to-br from-blue-50 to-green-50">
            {/* Header */}
            <header className="bg-white shadow-sm border-b border-gray-200">
                <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
                    <div className="flex items-center justify-between">
                        <div className="flex items-center space-x-3">
                            <div className="bg-gradient-to-r from-blue-500 to-green-500 p-2 rounded-lg">
                                <Sun className="h-6 w-6 text-white" />
                            </div>
                            <div>
                                <h1 className="text-2xl font-bold text-gray-900">{t('header.title')}</h1>
                                <p className="text-sm text-gray-600">{t('header.subtitle')}</p>
                            </div>
                        </div>
                        <div className="hidden sm:flex items-center space-x-4">
                            <div className="flex items-center space-x-2 text-sm text-gray-600">
                                <MapPin className="h-4 w-4" />
                                <span>{t('header.location')}</span>
                            </div>
                            <LanguageToggle />
                        </div>
                    </div>
                </div>
            </header>

            {/* Main Content */}
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                    {/* Left Panel - Route Form */}
                    <div className="lg:col-span-1 space-y-6">
                        <RouteForm
                            onSubmit={handleCalculateRoute}
                            loading={loading}
                        />

                        {error && (
                            <div className="bg-red-50 border border-red-200 rounded-lg p-4">
                                <div className="flex items-start space-x-3">
                                    <div className="flex-shrink-0">
                                        <div className="h-5 w-5 text-red-600">⚠️</div>
                                    </div>
                                    <div className="flex-1">
                                        <h3 className="text-sm font-medium text-red-800">{t('error.title')}</h3>
                                        <p className="text-sm text-red-700 mt-1">{error}</p>
                                    </div>
                                </div>
                            </div>
                        )}

                        {routeData && <RouteResults data={routeData} />}
                    </div>

                    {/* Right Panel - Map */}
                    <div className="lg:col-span-2">
                        <div className="bg-white rounded-lg shadow-lg overflow-hidden h-[600px] lg:h-[calc(100vh-180px)]">
                            <MapView routeData={routeData} loading={loading} />
                        </div>
                    </div>
                </div>
            </div>

            {/* Loading Overlay */}
            {loading && (
                <div className="fixed inset-0 bg-black bg-opacity-30 flex items-center justify-center z-50">
                    <div className="bg-white rounded-lg p-6 shadow-2xl flex items-center space-x-4">
                        <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
                        <span className="text-lg font-medium text-gray-900">
                            {t('loading.calculating')}
                        </span>
                    </div>
                </div>
            )}
        </div>
    );
}

export default App;
