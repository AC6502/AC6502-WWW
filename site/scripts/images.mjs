// Makes the web copies of one picture: WebP files at the widths the page asks
// for, and the data entry that shows them.
//
//   npm run images -- <picture> <name> [widths] [--background <color>]
//
//   <picture>  the original: a JPEG, PNG or anything else sharp reads
//   <name>     where the copies go, under public/img/, without a width or an
//              extension: "builds/ace-render" writes public/img/builds/ace-render-640.webp
//              and public/img/builds/ace-render-1280.webp
//   [widths]   comma-separated pixel widths, largest last (default 640,1280).
//              A width larger than the original is skipped, never enlarged.
//   --background <color>
//              fills a transparent picture's background with this color,
//              such as #0a0a0a, for one that is only ever shown on it: the
//              tour's renders (tools/build.py tours) are made this way.
//
// It prints the "file", "widths", "width" and "height" to paste into the
// picture's data entry. The original stays where it is: only the copies are
// tracked, so keep the original somewhere of your own.
import { makeCopies } from './lib/webp.mjs'

const args = process.argv.slice(2)
const at = args.indexOf('--background')
const background = at >= 0 ? args.splice(at, 2)[1] : null
const [input, name, list = '640,1280'] = args
if (!input || !name || (at >= 0 && !background)) {
  console.error('Usage: npm run images -- <picture> <name> [widths] [--background <color>]')
  process.exit(1)
}

const widths = list.split(',').map(Number).filter(Boolean)
console.log(JSON.stringify(await makeCopies(input, name, widths, background), null, 2))
