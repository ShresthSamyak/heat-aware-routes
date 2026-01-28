import React from 'react';
import { useTranslation } from 'react-i18next';
import { Clock, Navigation, Sun, TrendingUp, ThermometerSun } from 'lucide-react';

const RouteResults = ({ data }) => {
    const { t } = useTranslation();

    if (!data) return null;

    const { fastest_metrics, cool_metrics, shade_percentage, extra_time_minutes, extra_distance_meters, recommendation } = data;

    const formatTime = (seconds) => {
        const mins = Math.floor(seconds / 60);
        return `${mins} ${t('results.minutes')}`;
    };

    const formatDistance = (meters) => {
        if (meters >= 1000) {
            return `${(meters / 1000).toFixed(1)} km`;
        }
        return `${Math.round(meters)} m`;
    };

    return (
        <div className="bg-white rounded-lg shadow-lg p-6 space-y-6">
            <h2 className="text-xl font-bold text-gray-900">{t('results.title')}</h2>

            {/* Cool Route Highlights */}
            <div className="bg-gradient-to-r from-green-50 to-emerald-50 rounded-lg p-4 border-2 border-green-200">
                <div className="flex items-start space-x-3">
                    <div className="flex-shrink-0">
                        <Sun className="h-6 w-6 text-green-600" />
                    </div>
                    <div className="flex-1">
                        <h3 className="text-sm font-bold text-green-900 mb-1">{t('results.coolRouteTitle')}</h3>
                        <div className="grid grid-cols-2 gap-3 text-sm">
                            <div>
                                <span className="text-gray-600">{t('results.shade')}:</span>
                                <span className="ml-2 font-bold text-green-700">{shade_percentage.toFixed(0)}%</span>
                            </div>
                            <div>
                                <span className="text-gray-600">{t('results.time')}:</span>
                                <span className="ml-2 font-semibold text-gray-900">
                                    {formatTime(cool_metrics.total_duration_seconds)}
                                </span>
                            </div>
                            <div className="col-span-2">
                                <span className="text-gray-600">{t('results.distance')}:</span>
                                <span className="ml-2 font-semibold text-gray-900">
                                    {formatDistance(cool_metrics.total_distance_meters)}
                                </span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            {/* Fastest Route */}
            <div className="bg-blue-50 rounded-lg p-4 border border-blue-200">
                <div className="flex items-start space-x-3">
                    <div className="flex-shrink-0">
                        <Navigation className="h-5 w-5 text-blue-600" />
                    </div>
                    <div className="flex-1">
                        <h3 className="text-sm font-bold text-blue-900 mb-1">{t('results.fastestRouteTitle')}</h3>
                        <div className="grid grid-cols-2 gap-3 text-sm">
                            <div>
                                <span className="text-gray-600">{t('results.shade')}:</span>
                                <span className="ml-2 font-semibold text-gray-900">
                                    {fastest_metrics.average_shadow_coverage.toFixed(0)}%
                                </span>
                            </div>
                            <div>
                                <span className="text-gray-600">{t('results.time')}:</span>
                                <span className="ml-2 font-semibold text-gray-900">
                                    {formatTime(fastest_metrics.total_duration_seconds)}
                                </span>
                            </div>
                            <div className="col-span-2">
                                <span className="text-gray-600">{t('results.distance')}:</span>
                                <span className="ml-2 font-semibold text-gray-900">
                                    {formatDistance(fastest_metrics.total_distance_meters)}
                                </span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            {/* Trade-offs */}
            <div className="space-y-3">
                <h3 className="text-sm font-bold text-gray-900">{t('results.tradeoffs')}</h3>

                <div className="flex items-center justify-between bg-gray-50 rounded-lg p-3">
                    <div className="flex items-center space-x-2">
                        <Clock className="h-4 w-4 text-gray-600" />
                        <span className="text-sm text-gray-700">{t('results.extraTime')}</span>
                    </div>
                    <span className="text-sm font-bold text-gray-900">
                        +{extra_time_minutes.toFixed(1)} {t('results.minutes')}
                    </span>
                </div>

                <div className="flex items-center justify-between bg-gray-50 rounded-lg p-3">
                    <div className="flex items-center space-x-2">
                        <TrendingUp className="h-4 w-4 text-gray-600" />
                        <span className="text-sm text-gray-700">{t('results.extraDistance')}</span>
                    </div>
                    <span className="text-sm font-bold text-gray-900">
                        +{formatDistance(extra_distance_meters)}
                    </span>
                </div>

                <div className="flex items-center justify-between bg-green-50 rounded-lg p-3 border border-green-200">
                    <div className="flex items-center space-x-2">
                        <ThermometerSun className="h-4 w-4 text-green-600" />
                        <span className="text-sm text-gray-700">{t('results.moreShade')}</span>
                    </div>
                    <span className="text-sm font-bold text-green-700">
                        +{(shade_percentage - fastest_metrics.average_shadow_coverage).toFixed(0)}%
                    </span>
                </div>
            </div>

            {/* Recommendation */}
            <div className="pt-4 border-t border-gray-200">
                <div className="bg-blue-50 rounded-lg p-4">
                    <h3 className="text-sm font-bold text-gray-900 mb-2">💡 {t('results.recommendation')}</h3>
                    <p className="text-sm text-gray-700">{recommendation}</p>
                </div>
            </div>

            {/* Stats */}
            <div className="pt-4 border-t border-gray-200">
                <div className="grid grid-cols-2 gap-4 text-center">
                    <div>
                        <div className="text-2xl font-bold text-green-600">
                            {formatDistance(cool_metrics.total_shadow_meters)}
                        </div>
                        <div className="text-xs text-gray-600 mt-1">{t('results.shadedDistance')}</div>
                    </div>
                    <div>
                        <div className="text-2xl font-bold text-blue-600">
                            {formatTime(cool_metrics.total_duration_seconds)}
                        </div>
                        <div className="text-xs text-gray-600 mt-1">{t('results.totalTime')}</div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default RouteResults;
