import { readFileSync } from 'node:fs'
import tailwindcss from '@tailwindcss/vite'

// The builds, read here so every build's address is prerendered by name.
const site = JSON.parse(readFileSync(new URL('./data/site.json', import.meta.url), 'utf8')) as {
  order: string[]
}

export default defineNuxtConfig({
  compatibilityDate: '2026-12-01',
  devtools: { enabled: false },

  // A static page has no new builds to watch for: skip the app manifest fetch.
  experimental: { appManifest: false },

  css: [
    '@fontsource/inter/latin-400.css',
    '@fontsource/inter/latin-500.css',
    '@fontsource/inter/latin-600.css',
    '~/assets/css/main.css',
  ],

  vite: {
    plugins: [tailwindcss()],
  },

  runtimeConfig: {
    public: {
      // The footer's year: the year the site was built.
      buildYear: String(new Date().getFullYear()),
    },
  },

  app: {
    head: {
      htmlAttrs: { lang: 'en' },
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'theme-color', content: '#0a0a0a' },
      ],
      link: [
        { rel: 'icon', href: '/favicon.ico', sizes: '48x48 32x32 16x16' },
        { rel: 'apple-touch-icon', href: '/apple-touch-icon.png' },
        {
          rel: 'preload',
          as: 'font',
          type: 'font/woff2',
          href: '/fonts/BebasNeue-Regular.woff2',
          crossorigin: '',
        },
      ],
    },
  },

  nitro: {
    prerender: {
      // `/` shows the home build; each build also has its own address.
      routes: ['/', ...site.order.map((id) => `/${id}`), '/story', '/sitemap.xml', '/robots.txt'],
      crawlLinks: true,
      failOnError: true,
      // /ace is written as ace.html, which GitHub Pages serves at /ace
      // without redirecting to /ace/.
      autoSubfolderIndex: false,
    },
  },
})
