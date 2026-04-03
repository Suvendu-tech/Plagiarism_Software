import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/auth": { target: "http://127.0.0.1:5000", changeOrigin: true },
      "/upload": { target: "http://127.0.0.1:5000", changeOrigin: true },
      "/upload-text": { target: "http://127.0.0.1:5000", changeOrigin: true },
      "/check-plagiarism": { target: "http://127.0.0.1:5000", changeOrigin: true },
      "/job": { target: "http://127.0.0.1:5000", changeOrigin: true },
      "/report": { target: "http://127.0.0.1:5000", changeOrigin: true },
      "/history": { target: "http://127.0.0.1:5000", changeOrigin: true },
      "/export-report": { target: "http://127.0.0.1:5000", changeOrigin: true },
      "/health": { target: "http://127.0.0.1:5000", changeOrigin: true },
    },
  },
});
