import type { Picture } from '~/utils/types'

/** The <img> attributes for a picture made by `npm run images`. */
export function useImage() {
  const base = useRuntimeConfig().app.baseURL.replace(/\/$/, '')
  return (picture: Picture) => {
    // a drawing (tools/ports.py's) is one SVG at any width
    if (picture.file.endsWith('.svg')) {
      return { src: `${base}/img/${picture.file}`, width: picture.width, height: picture.height, alt: picture.alt }
    }
    const widths = picture.widths?.length ? picture.widths : [picture.width ?? 0]
    const url = (w: number) => `${base}/img/${picture.file}-${w}.webp`
    return {
      src: url(widths[widths.length - 1]!),
      srcset: widths.map((w) => `${url(w)} ${w}w`).join(', '),
      width: picture.width,
      height: picture.height,
      alt: picture.alt,
    }
  }
}
