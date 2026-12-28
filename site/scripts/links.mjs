// Checks every link on the generated site.
//
//   npm run generate && npm run links
//
// Reads .output/public: every href, src and srcset in its pages, every url() in its CSS, and every web address in
// data/ (the emulator menus' programs and carts, which the pages load only when one is picked). A path on the site
// must be a file there, and a #name must be an id on the page it points to. A web address is fetched, following
// redirects, and must answer 200. Two kinds are listed apart, not as failures: ac6502.org's own addresses while the
// domain serves nothing (the page's canonical and preview links, before the site is live), and pages behind
// Cloudflare's bot check (Tindie's store answers a script 403): open those in a browser.
// Exits 1 if anything fails.

import { readFileSync, readdirSync, existsSync, statSync } from 'node:fs'
import { join, dirname, basename } from 'node:path'
import { fileURLToPath } from 'node:url'

const site = join(dirname(fileURLToPath(import.meta.url)), '..')
const pub = join(site, '.output', 'public')
if (!existsSync(join(pub, 'index.html'))) {
  console.error('No .output/public/index.html: run npm run generate first.')
  process.exit(1)
}

const walk = (dir) => readdirSync(dir).flatMap((f) => {
  const p = join(dir, f)
  return statSync(p).isDirectory() ? walk(p) : [p]
})
const files = walk(pub)
const pages = files.filter((f) => f.endsWith('.html'))
const ids = new Map(pages.map((f) => [basename(f), new Set([...readFileSync(f, 'utf8').matchAll(/\bid="([^"]+)"/g)].map((m) => m[1]))]))

const internal = new Map()                                 // a path on the site: the pages that use it
const external = new Map()                                 // a web address: where it's used
const use = (map, key, where) => map.set(key, (map.get(key) || new Set()).add(where))

for (const f of pages) {
  const html = readFileSync(f, 'utf8')
  const page = basename(f)
  for (const m of html.matchAll(/\b(href|src|srcset|poster|content)="([^"]+)"/g)) {
    if (m[1] === 'content' && !/^https?:\/\//.test(m[2])) continue      // a meta's content: only its web addresses
    for (const part of m[2].split(/,\s*/)) {
      const u = part.trim().split(' ')[0].replaceAll('&amp;', '&')
      if (/^https?:\/\//.test(u)) use(external, u, page)
      else if (u.startsWith('#')) use(internal, '/' + (page === 'index.html' ? '' : page.replace(/\.html$/, '')) + u, page)
      else if (u.startsWith('/')) use(internal, u, page)
    }
  }
}
for (const f of files.filter((f) => f.endsWith('.css'))) {
  for (const m of readFileSync(f, 'utf8').matchAll(/url\(["']?([^"')]+)["']?\)/g)) {
    const u = m[1]
    if (u.startsWith('data:')) continue
    const p = u.startsWith('/') ? join(pub, u) : join(dirname(f), u)
    if (!existsSync(p)) use(internal, '(css) ' + u, basename(f))
  }
}
const data = walk(join(site, 'data')).filter((f) => f.endsWith('.json'))
for (const f of data) {
  for (const m of readFileSync(f, 'utf8').matchAll(/https?:\/\/[^\s"'`,;\\)]+/g)) use(external, m[0], 'data/' + f.split('/data/')[1])
}

const failed = []
for (const [u, where] of internal) {
  if (u.startsWith('(css) ')) { failed.push(`missing ${u.slice(6)} (${[...where].join(', ')})`); continue }
  const [path, frag] = decodeURI(u).split('#')
  const clean = path.split('?')[0]
  const target = [join(pub, clean), join(pub, clean + '.html'), join(pub, clean, 'index.html')].find((p) => existsSync(p) && statSync(p).isFile())
  if (!target) failed.push(`missing ${u} (${[...where].join(', ')})`)
  else if (frag && !ids.get(basename(target))?.has(frag)) failed.push(`no id #${frag} on ${basename(target)} (${[...where].join(', ')})`)
}

const notLive = [], blocked = []
const agent = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'
const queue = [...external.keys()].sort()
async function check(u, tries = 4) {
  try {
    const r = await fetch(u, { redirect: 'follow', headers: { 'User-Agent': agent, Range: 'bytes=0-0' }, signal: AbortSignal.timeout(30000) })
    if (r.status === 429 && tries > 1) {                   // asked too fast (GitHub): wait as long as it says, and again
      await new Promise((ok) => setTimeout(ok, 1000 * Math.min(Number(r.headers.get('retry-after')) || 10, 60)))
      return check(u, tries - 1)
    }
    const body = r.status === 403 ? await r.text() : ''
    if (r.status === 200 || r.status === 206) return
    if (r.status === 403 && /cloudflare|cf-chl|Just a moment/i.test(body + (r.headers.get('server') || ''))) blocked.push(u)
    else failed.push(`${r.status} ${u} (${[...external.get(u)].join(', ')})`)
  } catch (e) {
    if (new URL(u).hostname === 'ac6502.org') notLive.push(u)
    else failed.push(`${e.cause?.code || e.name} ${u} (${[...external.get(u)].join(', ')})`)
  }
}
const workers = Array.from({ length: 3 }, async () => { while (queue.length) await check(queue.shift()) })
await Promise.all(workers)

console.log(`${internal.size} paths on the site and ${external.size} web addresses, from ${pages.length} pages and ${data.length} data files.`)
if (notLive.length) console.log(`\nac6502.org serves nothing yet, so its ${notLive.length} addresses aren't checked:\n  ` + notLive.join('\n  '))
if (blocked.length) console.log(`\nBehind a bot check: open these in a browser:\n  ` + blocked.join('\n  '))
if (failed.length) console.log(`\nFailed:\n  ` + failed.join('\n  '))
else console.log('\nEvery other link answers.')
process.exit(failed.length ? 1 : 0)
