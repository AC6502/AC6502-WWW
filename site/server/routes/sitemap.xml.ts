import site from '../../data/site.json'

// Every address the site prerenders: the home page, one per build, and the story.
export default defineEventHandler((event) => {
  const today = new Date().toISOString().slice(0, 10)
  const paths = ['/', ...site.order.map((id) => `/${id}`), '/story']
  const urls = paths
    .map((path) => `  <url><loc>${site.url}${path}</loc><lastmod>${today}</lastmod></url>`)
    .join('\n')
  setHeader(event, 'content-type', 'application/xml; charset=utf-8')
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`
})
