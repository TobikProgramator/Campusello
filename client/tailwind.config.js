/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{vue,ts}'],
  theme: {
    extend: {
      fontFamily: { sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'] },
      boxShadow: { soft: '0 1px 2px rgb(24 24 27 / 0.04), 0 8px 24px rgb(24 24 27 / 0.035)' },
      // Mouse/trackpad only: touch screens of any size keep 44px tap targets
      screens: { fine: { raw: '(hover: hover) and (pointer: fine)' } },
    },
  },
  plugins: [],
}
