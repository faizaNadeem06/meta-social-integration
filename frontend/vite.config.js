import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  // GitHub Pages project site: https://faizanadeem06.github.io/meta-social-integration/
  base: process.env.GITHUB_PAGES === "true" ? "/meta-social-integration/" : "/",
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
  },
});
