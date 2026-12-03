import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// 开发环境：前端 5173，/api 代理到本地 FastAPI（生产由 Nginx 反代 /api -> api:8000）
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
    chunkSizeWarningLimit: 1500,
  },
});
