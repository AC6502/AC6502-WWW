import type { RouterConfig } from 'nuxt/schema'

// Switching builds (/ace to /cob) keeps the reader where they are on the page;
// a link to a section scrolls to it, below the sticky build menu.
export default {
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) return savedPosition
    const reduce = import.meta.client && window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (to.hash) return { el: to.hash, top: 80, behavior: reduce ? 'auto' : 'smooth' }
    if (to.name === from.name) return false
    return { top: 0 }
  },
} satisfies RouterConfig
