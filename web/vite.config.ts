import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { landingSummaryPlugin } from "./vite/landingSummaryPlugin.mjs";
import { exportValidationPlugin } from "./vite/exportValidationPlugin.mjs";
// Relative base so the built site works from any static file location.
// Tailwind is compiled at build time by its Vite plugin (no CDN, no runtime fetch).
export default defineConfig({
  plugins: [react(), tailwindcss(), landingSummaryPlugin(), exportValidationPlugin()],
  base: "./",
  // maplibre-gl 6 starts its worker from a file next to the module; pre-bundling would move the module away from it.
  build: {
    manifest: true,
    rollupOptions: {
      output: {
        manualChunks(id: string) {
          if (id.includes("node_modules/maplibre-gl")) return "vendor-maplibre";
          if (id.includes("node_modules/echarts") || id.includes("node_modules/zrender")) return "vendor-echarts";
          return undefined;
        },
      },
    },
  },
  optimizeDeps: { exclude: ["maplibre-gl"] },
});

