import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Proxy preparado para futura integração com os 4 microsserviços do back-end:
// ms-gestao (:8001), ms-ubs (:8002), ms-saude (:8003) e ms-agenda (:8004)
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api/v1/auth': { target: 'http://localhost:8001', changeOrigin: true },
      '/api/v1/gestao': { target: 'http://localhost:8001', changeOrigin: true },
      '/api/v1/ubs': { target: 'http://localhost:8002', changeOrigin: true },
      '/api/v1/saude': { target: 'http://localhost:8003', changeOrigin: true },
      '/api/v1/agendas': { target: 'http://localhost:8004', changeOrigin: true },
    },
  },
});
