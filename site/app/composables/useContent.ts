// Everything the page shows comes from data/. The components hold no copy.
import site from '../../data/site.json'
import links from '../../data/links.json'
import page from '../../data/page.json'
import emulatorsFile from '../../data/emulators.json'
import softwareFile from '../../data/software.json'
import carts from '../../data/carts.json'
import gamesFile from '../../data/games.json'
import galleryFile from '../../data/gallery.json'
import storyFile from '../../data/story.json'
import tourFile from '../../data/generated/tours.json'
import type { Build, Emulator, Game, Photo, Release, Software, Story, Tour } from '~/utils/types'

const buildFiles = import.meta.glob('../../data/builds/*.json', { eager: true, import: 'default' }) as Record<
  string,
  Omit<Build, 'tour'>
>
// Each build's tour, written by tools/build.py tours from tools/tours.json: the points are worked out from the
// boards' data, so this is the only copy the site has.
const tours = tourFile as unknown as Record<string, Tour>
// Written by scripts/releases.mjs when the site is built; missing is fine.
const releaseFiles = import.meta.glob('../../data/generated/releases.json', { eager: true, import: 'default' }) as Record<
  string,
  Record<string, Release>
>

const byId: Record<string, Build> = {}
for (const build of Object.values(buildFiles)) {
  const tour = tours[build.id]
  if (!tour) throw new Error(`data/generated/tours.json has no tour for "${build.id}": run tools/build.py tours`)
  byId[build.id] = { ...build, tour }
}
const builds: Build[] = site.order.map((id) => {
  const build = byId[id]
  if (!build) throw new Error(`data/site.json names a build "${id}" with no data/builds/${id}.json`)
  return build
})

const { _about: _e, ...emulators } = emulatorsFile as Record<string, unknown>
const { _about: _s, ...software } = softwareFile as Record<string, unknown>
const releases = Object.values(releaseFiles)[0] ?? {}

function release(id: string): Release {
  const found = releases[id]
  if (found) return found
  const repo = (emulators as Record<string, Emulator>)[id]?.repo
  const latest = `https://github.com/${repo}/releases/latest`
  return { version: null, page: latest, mac: latest, windows: latest, linux: latest, deb: latest, resolved: false }
}

export function useContent() {
  return {
    site,
    links: links as Record<string, string>,
    page,
    builds,
    byId,
    emulators: emulators as Record<string, Emulator>,
    software: software as Record<string, Software>,
    carts,
    games: gamesFile.games as Game[],
    photos: galleryFile.photos as Photo[],
    story: storyFile as Story,
    release,
  }
}
