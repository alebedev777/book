import path from "node:path";
import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const dir = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig(({ mode }) => ({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    fs: { allow: [path.resolve(dir, "..")] },
  },
  base: "./",
  build: {
    sourcemap: mode === "production" ? "hidden" : true,
  },
}));