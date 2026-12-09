// Puts a build's photo on the page: makes its web copies and points the
// build's `photo` entry at them, in one step, so each photo can go in on its
// own day.
//
//   npm run photo -- <build> <picture> [--background <colour>]
//
//   <build>    ace, cob, dev, kim or vcs: data/builds/<build>.json
//   <picture>  the original, a JPEG or PNG: 5:4, at least 2000 px wide (see
//              the README's *The build photos*)
//   --background <colour>
//              fills a transparent picture's background, as `npm run images`
//              does; a photo has none, so it is rarely needed
//
// It writes public/img/builds/<build>-photo-640.webp and -1280.webp, sets the
// entry's file, widths, width and height, and drops any stand-in marking (its
// `placeholder`). The `alt` is kept: check it still describes the photo. The
// copies the entry showed before (the render) are deleted when no other data
// file uses them. The original stays where it is: keep it somewhere of your own.
import { readdir, readFile, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import sharp from 'sharp'
import { makeCopies, removeCopies } from './lib/webp.mjs'

const DATA = join(dirname(fileURLToPath(import.meta.url)), '..', 'data')
const WIDTHS = [640, 1280]

const args = process.argv.slice(2)
const at = args.indexOf('--background')
const background = at >= 0 ? args.splice(at, 2)[1] : null
const [build, input] = args
const builds = (await readdir(join(DATA, 'builds'))).filter((f) => f.endsWith('.json')).map((f) => f.slice(0, -5))
if (!build || !input || (at >= 0 && !background) || !builds.includes(build)) {
  console.error(`Usage: npm run photo -- <${builds.join('|')}> <picture> [--background <colour>]`)
  process.exit(1)
}

const meta = await sharp(input).metadata()
const ratio = meta.width / meta.height
if (meta.width < 2000) console.error(`note: ${meta.width} px wide; the photos are meant to be at least 2000`)
if (Math.abs(ratio - 1.25) > 0.02) console.error(`note: ${meta.width}×${meta.height} is not 5:4; the hero shows it whole, on black`)

const path = join(DATA, 'builds', `${build}.json`)
const data = JSON.parse(await readFile(path, 'utf8'))
const before = data.photo.file
const entry = await makeCopies(input, `builds/${build}-photo`, WIDTHS, background)
Object.assign(data.photo, entry)
delete data.photo.placeholder
await writeFile(path, JSON.stringify(data, null, 2) + '\n')
console.error(`updated ${path}: photo is ${entry.file} (${entry.width}×${entry.height}). Check its alt: "${data.photo.alt}"`)

// The render it replaces, unless something else still shows it.
if (before && before !== entry.file && !(await usedElsewhere(before))) {
  for (const f of await removeCopies(before)) console.error(`removed ${f}`)
}

async function usedElsewhere(file) {
  const files = []
  const walk = async (dir) => {
    for (const e of await readdir(dir, { withFileTypes: true })) {
      if (e.isDirectory()) await walk(join(dir, e.name))
      else if (e.name.endsWith('.json')) files.push(join(dir, e.name))
    }
  }
  await walk(DATA)
  for (const f of files) if ((await readFile(f, 'utf8')).includes(`"${file}"`)) return true
  return false
}
