/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          'Inter',
          'system-ui',
          '-apple-system',
          'BlinkMacSystemFont',
          '"Segoe UI"',
          'sans-serif',
        ],
        mono: [
          '"JetBrains Mono"',
          'ui-monospace',
          'SFMono-Regular',
          'monospace',
        ],
      },
      colors: {
        brand: {
          brunswick: '#004D40',
          'brunswick-green': '#004D40',
          forest: '#15803D',
          'forest-green': '#15803D',
          frost: '#DCFCE7',
          'frost-blue': '#DCFCE7',
          chalk: '#F8F7F4',
          'chalk-white': '#F8F7F4',
          obsidian: '#111827',
          'obsidian-black': '#111827',
        },
        surface: {
          canvas: '#F8F7F4',
          card: '#FFFFFF',
          cardMuted: '#F3F4F6',
          darkStadium: '#0B221B',
          darkCard: '#112D24',
          border: '#E5E7EB',
          borderDark: '#1E4639',
        },
        action: {
          primary: '#15803D',
          primaryHover: '#004D40',
          primarySoftBg: '#DCFCE7',
          primarySoftText: '#004D40',
          danger: '#DC2626',
          dangerSoftBg: '#FEE2E2',
        },
      },
      borderRadius: {
        'brand-sm': '6px',
        'brand-md': '10px',
        'brand-lg': '14px',
        'brand-xl': '18px',
      },
      boxShadow: {
        'apple-sm':
          '0 1px 2px rgba(17, 24, 39, 0.04), 0 1px 1px rgba(17, 24, 39, 0.02)',
        'apple-md':
          '0 4px 12px -2px rgba(17, 24, 39, 0.06), 0 2px 4px -1px rgba(17, 24, 39, 0.03)',
        'apple-lg':
          '0 20px 40px -12px rgba(17, 24, 39, 0.1), 0 4px 12px -2px rgba(17, 24, 39, 0.04)',
      },
      transitionTimingFunction: {
        spring: 'cubic-bezier(0.16, 1, 0.3, 1)',
      },
    },
  },
  plugins: [],
};
