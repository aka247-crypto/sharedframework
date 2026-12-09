import { defineConfig } from "vite"
import vue from "@vitejs/plugin-vue"

// Merge this proxy into your Vue project's existing Vite configuration.
export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
})
