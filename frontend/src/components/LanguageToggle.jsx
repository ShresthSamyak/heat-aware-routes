import React from 'react';
import { useTranslation } from 'react-i18next';
import { Globe } from 'lucide-react';

const LanguageToggle = () => {
    const { i18n, t } = useTranslation();
    const currentLanguage = i18n.language;

    const toggleLanguage = () => {
        const newLang = currentLanguage === 'en' ? 'hi' : 'en';
        i18n.changeLanguage(newLang);
    };

    return (
        <button
            onClick={toggleLanguage}
            className="flex items-center space-x-2 px-3 py-2 rounded-lg bg-gray-100 hover:bg-gray-200 transition-colors duration-200"
            title={currentLanguage === 'en' ? 'Switch to Hindi' : 'अंग्रेज़ी में स्विच करें'}
        >
            <Globe className="h-4 w-4 text-gray-600" />
            <span className="text-sm font-medium text-gray-700">
                {currentLanguage === 'en' ? t('language.hindi') : t('language.english')}
            </span>
        </button>
    );
};

export default LanguageToggle;
