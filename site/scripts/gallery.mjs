// Puts a photo in the gallery: makes its web copies and its square thumbnail,
// and writes them into its entry in data/gallery.json.
//
//   npm run gallery -- <picture> <id> [--thumb <x>,<y>,<size>]
//
//   <picture>  the original, a JPEG or PNG, at least 1600 px on its longer side
//   <id>       the photo's name in the gallery, in lowercase with hyphens:
//              "kim-from-above"
//   --thumb    the square to cut the thumbnail from: its center, across and
//              down, and its side, each a percentage: of the picture's width,
//              of its height, and of its shorter side. Without it, the largest
//              square in the middle (50,50,100).
//
// A new id is added at the end of the gallery, with its words still to write in
// [square brackets]. Run again for one that is there, it remakes the pictures
// and keeps the words and the place in the row. The copies carry none of the
// original's metadata, such as where it was taken. The original stays where it
// is: keep it somewhere of your own.
import { readFile, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import sharp from 'sharp'
import { makeCopies } from './lib/webp.mjs'

const DATA = join(dirname(fileURLToPath(import.meta.url)), '..', 'data', 'gallery.json')

const args = process.argv.slice(2)
const at = args.indexOf('--thumb')
const [x, y, size] = (at >= 0 ? args.splice(at, 2)[1] ?? '' : '50,50,100').split(',').map(Number)
const [input, id] = args
if (!input || !/^[a-z0-9-]+$/.test(id ?? '') || ![x, y, size].every((n) => n >= 0 && n <= 100) || !size) {
  console.error('Usage: npm run gallery -- <picture> <id> [--thumb <x>,<y>,<size>]')
  process.exit(1)
}

// Turned the way it was held first, so the thumbnail is cut from what the eye sees.
const { data: upright, info } = await sharp(input).rotate().toBuffer({ resolveWithObject: true })
const side = Math.round((Math.min(info.width, info.height) * size) / 100)
const place = (percent, length) => Math.round(Math.min(Math.max((length * percent) / 100 - side / 2, 0), length - side))
const square = await sharp(upright)
  .extract({ left: place(x, info.width), top: place(y, info.height), width: side, height: side })
  .toBuffer()

const image = await makeCopies(input, `gallery/${id}`, info.width >= info.height ? [800, 1600] : [600, 1200])
const thumb = await makeCopies(square, `gallery/${id}-thumb`, [160, 320])

const gallery = JSON.parse(await readFile(DATA, 'utf8'))
let photo = gallery.photos.find((p) => p.id === id)
if (!photo) {
  photo = { id, title: '[Title]', date: '[Month and year]', text: '[Description]', image: { alt: '[Alt text]' }, thumb: {} }
  gallery.photos.push(photo)
  console.error(`added ${id}: write its title, date, text and alt in data/gallery.json`)
}
photo.image = { ...image, alt: photo.image.alt }
photo.thumb = { ...thumb, alt: '' }
await writeFile(DATA, JSON.stringify(gallery, null, 2) + '\n')
