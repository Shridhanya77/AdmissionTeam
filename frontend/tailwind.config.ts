import type { Config } from 'tailwindcss';

export default <Config>{
  content: [
    './app/**/*.{ts,tsx}',
    './components/**/*.{ts,tsx}',
    './pages/**/*.{ts,tsx}',
    './src/**/*.{ts,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        primary: '#173F35',
        accent: '#C6A15B',
        ivory: '#F7F5EF',
        terracotta: '#A65B45',
        sage: '#E7EBE6',
        charcoal: '#292D2B',
        muted: '#77847C',
        success: '#27AE60',
        danger: '#C0392B',
      },
      fontFamily: {
        sans: ['Manrope', 'Segoe UI', 'sans-serif'],
        display: ['Playfair Display', 'Georgia', 'serif'],
      },
    },
  },
  plugins: [],
};