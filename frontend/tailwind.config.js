/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#0A0E17',
          900: '#0F1626',
          800: '#1A2338',
          700: '#28334C',
        },
        ink: {
          900: '#10151F',
          500: '#5B6778',
          300: '#94A0B2',
        },
        line: '#E2E6EC',
        solar: {
          400: '#F5BD66',
          500: '#F2A93B',
          600: '#DB8F1F',
          700: '#B8730F',
        },
        volt: {
          400: '#5B9DF7',
          500: '#2F82F5',
          600: '#1D68D6',
        },
        good: { 500: '#3AAE6E', 600: '#1F9D55' },
        warn: { 500: '#E08A1E', 600: '#C06F0C' },
        crit: { 500: '#E0384B', 600: '#C2233A' },
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', 'system-ui', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'ui-monospace', 'monospace'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(16,21,31,0.04), 0 1px 8px rgba(16,21,31,0.05)',
      },
    },
  },
  plugins: [],
}
