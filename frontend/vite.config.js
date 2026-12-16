import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const proxyTarget = process.env.VITE_PROXY_TARGET || "http://backend:5000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: proxyTarget,
        changeOrigin: true,
      },
      "/apidocs": {
        target: proxyTarget,
        changeOrigin: true,
      },
      "/apispec_1.json": {
        target: proxyTarget,
        changeOrigin: true,
      },
      "/flasgger_static": {
        target: proxyTarget,
        changeOrigin: true,
      },
    },
  },
});
