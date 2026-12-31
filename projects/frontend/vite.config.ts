/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// FE_* only; PORT is the backend's, per docs/reference/configuration.md.
const port = Number(process.env.FE_PORT) || 5173

export default defineConfig({
  plugins: [react()],
  server: {
    host: process.env.FE_HOST || 'localhost',
    port,
    // Vite auto-allows localhost and IPs; this adds custom DNS names.
    allowedHosts: process.env.FE_ALLOWED_HOSTS
      ? process.env.FE_ALLOWED_HOSTS.split(',').map((h) => h.trim()).filter(Boolean)
      : undefined,
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/__tests__/setup.ts'],
    css: true,
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("@xyflow/react")) return "vendor-reactflow";
          if (id.includes("katex") || id.includes("react-markdown") || id.includes("remark-math") || id.includes("rehype-katex")) return "vendor-math";
        },
      },
    },
  },
})
