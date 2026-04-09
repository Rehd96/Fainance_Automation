import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

const BASE = process.env.VITE_BASE || "/";

export default defineConfig({
  base: BASE,
  plugins: [vue()],
  server: {
    proxy: {
      "/api":       { target: "http://backend:3000", changeOrigin: true },
      "/socket.io": { target: "http://backend:3000", ws: true },
    },
  },
});
