/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: [
    './core/templates/**/*.html',
    './core/forms.py',
    './static/js/**/*.js',
  ],
  theme: {
    extend: {
      colors: {
        af: {
          porcelain: 'rgb(var(--af-porcelain-rgb) / <alpha-value>)',
          surface: 'rgb(var(--af-surface-rgb) / <alpha-value>)',
          ink: 'rgb(var(--af-ink-rgb) / <alpha-value>)',
          body: 'rgb(var(--af-body-rgb) / <alpha-value>)',
          muted: 'rgb(var(--af-muted-rgb) / <alpha-value>)',
          border: 'rgb(var(--af-border-rgb) / <alpha-value>)',
          'border-strong': 'rgb(var(--af-border-strong-rgb) / <alpha-value>)',
          pink: 'rgb(var(--af-pink-rgb) / <alpha-value>)',
          lilac: 'rgb(var(--af-lilac-rgb) / <alpha-value>)',
          blush: 'rgb(var(--af-blush-rgb) / <alpha-value>)',
          buttercream: 'rgb(var(--af-buttercream-rgb) / <alpha-value>)',
          selected: 'rgb(var(--af-selected-rgb) / <alpha-value>)',
          plum: 'rgb(var(--af-plum-rgb) / <alpha-value>)',
          'plum-hover': 'rgb(var(--af-plum-hover-rgb) / <alpha-value>)',
          'lilac-ink': 'rgb(var(--af-lilac-ink-rgb) / <alpha-value>)',
          deep: 'rgb(var(--af-deep-rgb) / <alpha-value>)',
          'deep-soft': 'rgb(var(--af-deep-soft-rgb) / <alpha-value>)',
          'on-dark': 'rgb(var(--af-on-dark-rgb) / <alpha-value>)',
          'on-dark-muted': 'rgb(var(--af-on-dark-muted-rgb) / <alpha-value>)',
          success: 'rgb(var(--af-success-rgb) / <alpha-value>)',
          warning: 'rgb(var(--af-warning-rgb) / <alpha-value>)',
          error: 'rgb(var(--af-error-rgb) / <alpha-value>)',
        },
      },
      fontFamily: {
        display: ['"Bodoni Moda"', 'Georgia', 'Times New Roman', 'serif'],
        sans: ['"Space Grotesk"', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['"Space Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        studio: '0 2px 8px rgba(48, 36, 49, 0.06), 0 14px 32px rgba(48, 36, 49, 0.07)',
        'studio-sm': '0 1px 4px rgba(48, 36, 49, 0.07)',
        'studio-md': '0 8px 26px rgba(48, 36, 49, 0.12)',
        'studio-lg': '0 20px 44px rgba(22, 14, 24, 0.28)',
      },
    },
  },
  plugins: [
    require('@tailwindcss/forms'),
    require('@tailwindcss/aspect-ratio'),
  ],
};
