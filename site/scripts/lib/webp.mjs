// The web copies of one picture, shared by images.mjs and photo.mjs: WebP files
// at the widths the page asks for, under public/img/, and the data entry that
// shows them.
import sharp from 'sharp'
import { mkdir, readdir, unlink } from 'node:fs/promises'
import { basename, dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

/** public/img/, where every picture's copies go. */
export const IMG = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'public', 'img')

/**
 * Writes public/img/<name>-<width>.webp for each width no larger than the
 * original (never enlarged; the original's own width if all are larger).
 * A transparent picture is filled with `background` when one is given.
 * Returns the entry's { file, widths, width, height }.
 */
export async function makeCopies(input, name, widths = [640, 1280], background = null, log = console.error) {
  const meta = await sharp(input).metadata()
  const sorted = [...widths].sort((a, b) => a - b)
  const kept = sorted.filter((w) => w <= meta.width)
  if (!kept.length) kept.push(meta.width)

  await mkdir(dirname(join(IMG, name)), { recursive: true })
  let height = 0
  for (const w of kept) {
    const out = join(IMG, `${name}-${w}.webp`)
    let image = sharp(input).rotate().resize({ width: w })
    if (background) image = image.flatten({ background })
    const info = await image.webp({ quality: 78, alphaQuality: 90 }).toFile(out)
    height = info.height
    log(`wrote ${out} (${info.width}×${info.height}, ${Math.round(info.size / 1024)} KB)`)
  }
  return { file: name, widths: kept, width: kept.at(-1), height }
}

/** Deletes every public/img/<name>-<width>.webp. Returns the files removed. */
export async function removeCopies(name) {
  const dir = dirname(join(IMG, name))
  const stem = basename(name)
  let files = []
  try { files = await readdir(dir) } catch { return [] }
  const gone = files.filter((f) => new RegExp(`^${stem.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}-\\d+\\.webp$`).test(f))
  for (const f of gone) await unlink(join(dir, f))
  return gone.map((f) => join(dir, f))
}
