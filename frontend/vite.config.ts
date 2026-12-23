import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { VitePWA } from 'vite-plugin-pwa'
import fs from 'node:fs'
import { fileURLToPath } from 'node:url'


// https://vite.dev/config/
export default defineConfig(({ mode }) => ({
  plugins: [
    vue(),
    // PWA 仅在生产构建时启用，开发模式禁用避免 Service Worker 缓存干扰
    ...(mode === 'production'
      ? [
          VitePWA({
            registerType: 'autoUpdate',
            workbox: {
              globPatterns: ['**/*.{js,css,html,ico,png,svg,woff2}'],
              runtimeCaching: [
                {
                  urlPattern: /^\/api\/v1\//,
                  handler: 'NetworkFirst',
                  options: {
                    cacheName: 'api-cache',
                    expiration: { maxEntries: 100, maxAgeSeconds: 3600 },
                  },
                },
              ],
            },
            manifest: {
              name: 'Qinlo-s',
              short_name: 'Qinlo-s',
              description: '轻量化通用商业助手',
              theme_color: '#1989fa',
              icons: [
                { src: '/pwa-192x192.png', sizes: '192x192', type: 'image/png' },
                { src: '/pwa-512x512.png', sizes: '512x512', type: 'image/png' },
              ],
            },
          }),
        ]
      : []),
  ],
  server: {
    // 监听所有网络接口，移动端才能访问
    host: '0.0.0.0',
    // HTTPS 自签名证书，SAN 包含 localhost，移动端摄像头需 HTTPS
    https: {
      key: fs.readFileSync(fileURLToPath(new URL('./certs/localhost-key.pem', import.meta.url))),
      cert: fs.readFileSync(fileURLToPath(new URL('./certs/localhost.pem', import.meta.url))),
    },
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      '/docs': 'http://127.0.0.1:8000',
      '/uploads': 'http://127.0.0.1:8000',
    },
  },
}))
