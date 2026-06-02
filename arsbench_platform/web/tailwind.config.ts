import type { Config } from 'tailwindcss'

const config: Config = {
  content: [
    './pages/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        // Academic color palette
        navy: {
          50: '#f0f4f8',
          100: '#d9e2ec',
          200: '#bcccdc',
          300: '#9fb3c8',
          400: '#829ab1',
          500: '#627d98',
          600: '#486581',
          700: '#334e68',
          800: '#243b53',
          900: '#1e3a5f',
          950: '#102a43',
        },
        accent: {
          amber: '#d97706',
          emerald: '#059669',
          rose: '#e11d48',
        },
      },
      fontFamily: {
        serif: ['IBM Plex Serif', 'Georgia', 'serif'],
        sans: ['IBM Plex Sans', 'system-ui', 'sans-serif'],
        mono: ['IBM Plex Mono', 'monospace'],
      },
      typography: {
        DEFAULT: {
          css: {
            maxWidth: 'none',
            color: '#243b53',
            h1: {
              fontFamily: 'IBM Plex Serif, Georgia, serif',
              fontWeight: '600',
            },
            h2: {
              fontFamily: 'IBM Plex Serif, Georgia, serif',
              fontWeight: '600',
            },
            h3: {
              fontFamily: 'IBM Plex Serif, Georgia, serif',
              fontWeight: '500',
            },
          },
        },
      },
    },
  },
  plugins: [],
}
export default config
