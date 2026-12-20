import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
// Relative base so the built site works from any static file location.
// Tailwind is compiled at build time by its Vite plugin (no CDN, no runtime fetch).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: "./",
  // maplibre-gl 6 starts its worker from a file next to the module; pre-bundling would move the module away from it.
  optimizeDeps: { exclude: ["maplibre-gl"] },
});

