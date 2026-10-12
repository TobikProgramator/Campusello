import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    vue(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: [
        'campusledger.svg',
        'icons/campusledger-180.png',
        'icons/campusledger-192.png',
        'icons/campusledger-512.png',
        'push-sw.js',
      ],
      manifest: {
        name: 'CampusLedger',
        short_name: 'CampusLedger',
        description: 'Studentský přehled osobních financí.',
        theme_color: '#2563eb',
        background_color: '#fafafa',
        display: 'standalone',
        start_url: '/',
        scope: '/',
        lang: 'cs',
        icons: [
          {
            src: '/icons/campusledger-192.png',
            sizes: '192x192',
            type: 'image/png',
          },
          {
            src: '/icons/campusledger-512.png',
            sizes: '512x512',
            type: 'image/png',
          },
          {
            src: '/icons/campusledger-512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'maskable',
          },
        ],
      },
      workbox: {
        navigateFallbackDenylist: [/^\/api\//, /^\/uploads\//],
        importScripts: ['/push-sw.js'],
      },
    }),
  ],
})
