/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './app/**/*.{js,ts,jsx,tsx}',
    './components/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        gold: {
          100: '#f5e6c8',
          200: '#efd49a',
          300: '#e6bf6e',
          400: '#d4a843',
          500: '#c8a96e',
          600: '#a8832a',
          700: '#8b6914',
          800: '#6b4f0d',
          900: '#3d2c05',
        },
        ink: {
          50:  '#f5f0e8',
          100: '#e8dcc8',
          900: '#0d0a07',
          950: '#080604',
        }
      },
      fontFamily: {
        display: ['Cinzel', 'Georgia', 'serif'],
        body:    ['Crimson Pro', 'Georgia', 'serif'],
        mono:    ['JetBrains Mono', 'monospace'],
      },
      animation: {
        'fade-up':   'fadeUp 0.4s ease forwards',
        'shimmer':   'shimmer 3s linear infinite',
        'pulse-dot': 'pulseDot 1.5s ease-in-out infinite',
      },
      keyframes: {
        fadeUp: {
          from: { opacity: '0', transform: 'translateY(12px)' },
          to:   { opacity: '1', transform: 'translateY(0)' },
        },
        shimmer: {
          '0%':   { backgroundPosition: '-200% center' },
          '100%': { backgroundPosition: '200% center' },
        },
        pulseDot: {
          '0%, 100%': { opacity: '0.4', transform: 'scale(1)' },
          '50%':      { opacity: '1',   transform: 'scale(1.15)' },
        },
      },
    },
  },
  plugins: [],
};
