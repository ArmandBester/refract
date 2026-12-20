import { resolve } from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      input: {
        index: resolve(__dirname, "index.html"),
        glide: resolve(__dirname, "glide.html"),
        dsg: resolve(__dirname, "dsg.html"),
      },
    },
  },
});
