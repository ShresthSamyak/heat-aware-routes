/** @type {import('tailwindcss').Config} */
export default {
    content: [
        "./index.html",
        "./src/**/*.{js,ts,jsx,tsx}",
    ],
    theme: {
        extend: {
            colors: {
                'cool-blue': '#3b82f6',
                'cool-green': '#10b981',
            },
        },
    },
    plugins: [],
}
