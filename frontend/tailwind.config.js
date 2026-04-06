/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{vue,js}"],
  theme: {
    extend: {
      colors: {
        surface:  "#0f172a",
        card:     "#1e293b",
        border:   "#334155",
        muted:    "#64748b",
      },
    },
  },
};
