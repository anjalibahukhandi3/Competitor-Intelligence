const token = (name) => `rgb(var(--${name}) / <alpha-value>)`

/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './src/components/**/*.{js,jsx}',
    './src/app/**/*.{js,jsx}',
  ],
  darkMode: 'class',
  theme: {
    extend: {
      // Values live in globals.css, once for light and once for dark.
      colors: {
        ground: token('ground'),
        paper: token('paper'),
        panel: token('panel'),
        ink: token('ink'),
        muted: token('muted'),
        line: token('line'),
        edge: token('edge'),
        mark: token('mark'),
        'mark-ink': token('mark-ink'),
        danger: token('danger'),
        key: token('key'),
        'key-deep': token('key-deep'),
        'on-key': token('on-key'),
        stage: token('stage'),
      },
      borderRadius: {
        sheet: '14px',
        control: '9px',
      },
      fontFamily: {
        display: ['var(--font-archivo)', 'Arial', 'sans-serif'],
        sans: ['var(--font-figtree)', 'Segoe UI', 'Helvetica Neue', 'Arial', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
