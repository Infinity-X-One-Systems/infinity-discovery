import type { Config } from 'tailwindcss';

const config: Config = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        discovery: {
          bg: '#0a0e1a',
          surface: '#111827',
          border: '#1e2d45',
          muted: '#1f2d42',
          navy: '#0d1b2e',
          blue: {
            DEFAULT: '#1e3a5f',
            light: '#2563eb',
            bright: '#3b82f6',
          },
          purple: {
            DEFAULT: '#3b1f6e',
            light: '#7c3aed',
            bright: '#8b5cf6',
          },
          gold: {
            DEFAULT: '#b8860b',
            light: '#d4a017',
            bright: '#f59e0b',
          },
          teal: '#0d9488',
          green: '#10b981',
          red: '#ef4444',
          orange: '#f97316',
        },
      },
      backgroundImage: {
        'grid-pattern':
          'linear-gradient(rgba(30,58,95,0.15) 1px, transparent 1px), linear-gradient(90deg, rgba(30,58,95,0.15) 1px, transparent 1px)',
        'gradient-radial': 'radial-gradient(var(--tw-gradient-stops))',
        'hero-gradient':
          'linear-gradient(135deg, #0a0e1a 0%, #0d1b2e 50%, #111827 100%)',
      },
      backgroundSize: {
        grid: '40px 40px',
      },
      fontFamily: {
        mono: ['JetBrains Mono', 'Fira Code', 'monospace'],
      },
      boxShadow: {
        'glow-blue': '0 0 20px rgba(59,130,246,0.3)',
        'glow-purple': '0 0 20px rgba(139,92,246,0.3)',
        'glow-gold': '0 0 20px rgba(245,158,11,0.3)',
        card: '0 4px 24px rgba(0,0,0,0.4)',
      },
      animation: {
        pulse: 'pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'spin-slow': 'spin 3s linear infinite',
        shimmer: 'shimmer 1.5s infinite',
      },
      keyframes: {
        shimmer: {
          '0%': { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
      },
    },
  },
  plugins: [],
};

export default config;
