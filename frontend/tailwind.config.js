/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        slot: {
          available: '#22C55E',
          held: '#F59E0B',
          booked: '#10B981',
          inplay: '#3B82F6',
          overdue: '#EF4444',
          completed: '#6B7280',
        },
      },
    },
  },
  plugins: [],
};
