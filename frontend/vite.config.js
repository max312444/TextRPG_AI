import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/player': 'http://backend:8000',
      '/game':   'http://backend:8000',
      '/health': 'http://backend:8000',
    }
  }
})
