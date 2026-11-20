/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
      colors: {
        ubs: {
          navy: '#004489',
          navyDark: '#003366',
          sidebar: '#EEF4FF',
          mint: '#7CE7AC',
          mintText: '#064E3B',
        },
      },
    },
  },
  plugins: [],
};
