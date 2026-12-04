// Looks up the latest release of each emulator on GitHub when the site is
// built, so the download buttons name the current version and its files.
//
// It writes data/generated/releases.json, which is not tracked. It never fails
// the build: offline, rate-limited or given a release without the expected
// files, a button falls back to the release's "latest" page on GitHub.
// A GITHUB_TOKEN in the environment raises the rate limit (CI sets one).
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const site = join(dirname(fileURLToPath(import.meta.url)), '..')
const emulators = JSON.parse(await readFile(join(site, 'data', 'emulators.json'), 'utf8'))
const out = join(site, 'data', 'generated', 'releases.json')

// Each download, by the end of its asset's file name.
const FILES = {
  mac: /-mac-arm64\.dmg$/,
  windows: /-win-x64\.exe$/,
  linux: /-linux-x86_64\.AppImage$/,
  deb: /_amd64\.deb$/,
}

async function latest(repo) {
  const page = `https://github.com/${repo}/releases/latest`
  const result = { version: null, page, mac: page, windows: page, linux: page, deb: page, resolved: false }
  const headers = { Accept: 'application/vnd.github+json', 'User-Agent': 'ac6502-www-build' }
  if (process.env.GITHUB_TOKEN) headers.Authorization = `Bearer ${process.env.GITHUB_TOKEN}`
  try {
    const res = await fetch(`https://api.github.com/repos/${repo}/releases/latest`, {
      headers,
      signal: AbortSignal.timeout(10_000),
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const release = await res.json()
    result.version = String(release.tag_name || '').replace(/^v/, '') || null
    if (release.html_url) result.page = release.html_url
    for (const [key, pattern] of Object.entries(FILES)) {
      const asset = (release.assets || []).find((a) => pattern.test(a.name))
      result[key] = asset ? asset.browser_download_url : page
    }
    result.resolved = true
    console.log(`releases: ${repo} ${result.version}`)
  } catch (err) {
    console.warn(`releases: ${repo} not resolved (${err.message}); the buttons link to ${page}`)
  }
  return result
}

const releases = {}
for (const [id, emulator] of Object.entries(emulators)) {
  if (emulator.repo) releases[id] = await latest(emulator.repo)
}

await mkdir(dirname(out), { recursive: true })
await writeFile(out, JSON.stringify(releases, null, 2) + '\n')
