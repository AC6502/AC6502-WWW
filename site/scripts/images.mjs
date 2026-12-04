// Makes the web copies of one picture: WebP files at the widths the page asks
// for, and the data entry that shows them.
//
//   npm run images -- <picture> <name> [widths]
//
//   <picture>  the original: a JPEG, PNG or anything else sharp reads
//   <name>     where the copies go, under public/img/, without a width or an
//              extension: "photos/ace" writes public/img/photos/ace-640.webp
//              and public/img/photos/ace-1280.webp
//   [widths]   comma-separated pixel widths, largest last (default 640,1280).
//              A width larger than the original is skipped, never enlarged.
//
// It prints the "file", "widths", "width" and "height" to paste into the
// picture's data entry. The original stays where it is: only the copies are
// tracked, so keep the original somewhere of your own.
import sharp from 'sharp'
import { mkdir } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const [input, name, list = '640,1280'] = process.argv.slice(2)
if (!input || !name) {
  console.error('Usage: npm run images -- <picture> <name> [widths]')
  process.exit(1)
}

const root = join(dirname(fileURLToPath(import.meta.url)), '..', 'public', 'img')
const meta = await sharp(input).metadata()
const asked = list.split(',').map(Number).filter(Boolean).sort((a, b) => a - b)
const widths = asked.filter((w) => w <= meta.width)
if (!widths.length) widths.push(meta.width)

await mkdir(dirname(join(root, name)), { recursive: true })
let height = 0
for (const w of widths) {
  const out = join(root, `${name}-${w}.webp`)
  const info = await sharp(input).rotate().resize({ width: w }).webp({ quality: 78, alphaQuality: 90 }).toFile(out)
  height = info.height
  console.error(`wrote ${out} (${info.width}×${info.height}, ${Math.round(info.size / 1024)} KB)`)
}

console.log(JSON.stringify({ file: name, widths, width: widths.at(-1), height }, null, 2))
