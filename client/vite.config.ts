import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    vue(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: [
        'campusello.svg',
        'favicon.svg',
        'campusledger.svg',
        'icons/campusello-180.png',
        'icons/campusello-192.png',
        'icons/campusello-512.png',
        'icons/campusledger-180.png',
        'icons/campusledger-192.png',
        'icons/campusledger-512.png',
        'push-sw.js',
      ],
      manifest: {
        name: 'Campusello',
        short_name: 'Campusello',
        description: 'Studentský přehled osobních financí.',
        theme_color: '#09090b',
        background_color: '#fafafa',
        display: 'standalone',
        start_url: '/',
        scope: '/',
        lang: 'cs',
        icons: [
          {
            src: '/icons/campusello-192.png',
            sizes: '192x192',
            type: 'image/png',
          },
          {
            src: '/icons/campusello-512.png',
            sizes: '512x512',
            type: 'image/png',
          },
          {
            src: '/icons/campusello-512.png',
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
