/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react';
import { defineConfig, type Plugin } from 'vite';
import { VitePWA } from 'vite-plugin-pwa';
import { tokens } from './src/design/tokens.ts';

/** Browser UI colour from the design tokens, so it is not duplicated in index.html. */
const themeColorMeta = (): Plugin => ({
  name: 'annasetu-theme-color',
  transformIndexHtml: () => [
    { tag: 'meta', attrs: { name: 'theme-color', content: tokens.color.primary }, injectTo: 'head' },
  ],
});

export default defineConfig({
  plugins: [
    react(),
    themeColorMeta(),
    VitePWA({
      registerType: 'autoUpdate',
      injectRegister: 'auto',
      includeAssets: ['icons/icon.svg', 'icons/apple-touch-icon.png'],
      manifest: {
        name: 'AnnaSetu',
        short_name: 'AnnaSetu',
        description: 'Rescue surplus food safely for Delhi shelters.',
        lang: 'en',
        start_url: '/',
        scope: '/',
        display: 'standalone',
        orientation: 'any',
        theme_color: tokens.color.primary,
        background_color: tokens.color.winterSkyTop,
        icons: [
          { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: '/icons/maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // App shell only. API responses are never cached: food safety data must be live.
        globPatterns: ['**/*.{js,css,html,svg,png,woff2}'],
        navigateFallback: '/index.html',
        cleanupOutdatedCaches: true,
        // Shows Web Push notifications and opens their deep link (D90).
        importScripts: ['push-sw.js'],
      },
    }),
  ],
  build: {
    rollupOptions: {
      output: {
        // Amplify's SPA rewrite sends unknown extensions like .mjs to index.html, which broke the
        // MapLibre worker (src/lib/maplibre.ts). Emit it as .js so it is served as JavaScript.
        assetFileNames: (asset) =>
          asset.names?.[0]?.endsWith('.mjs') ? 'assets/[name]-[hash].js' : 'assets/[name]-[hash][extname]',
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    css: false,
  },
});
