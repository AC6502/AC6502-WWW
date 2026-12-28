// The shapes of the files in data/. See site/README.md for what each holds.

/** A picture. With no `file` it is drawn as a striped box with `placeholder` written on it. */
export interface Picture {
  /** Under public/img/, without the width or extension: "builds/ace-render" for builds/ace-render-1280.webp; or an SVG drawing with
   * its extension, "ports/ace.svg", served as it is. */
  file: string
  /** The widths written by `npm run images`, smallest first. */
  widths?: number[]
  width?: number
  height?: number
  alt: string
  /** Marks a stand-in: the text of an empty box, or a note under a picture that is there. */
  placeholder?: string
}

/** One photo in the gallery, from data/gallery.json. */
export interface Photo {
  id: string
  title: string
  date: string
  text: string
  image: Picture
  /** Cut square. Its link carries the title, so its alt is empty. */
  thumb: Picture
}

/** One piece of a story section: exactly one of `text`, `photo`, `picture` and `code`. */
export interface StoryBlock {
  /** A paragraph. [label](address) is a link, and *words* are in italics. */
  text?: string
  /** The id of a photo in data/gallery.json. */
  photo?: string
  picture?: Picture
  caption?: string
  /** Lines shown as a screen, described by `label`. */
  code?: string[]
  label?: string
}

/** The page at /story, from data/story.json. */
export interface Story {
  eyebrow: string
  title: string
  lede: string
  byline: string
  seo: { title: string; description: string }
  preview: Picture
  sections: { id: string; when: string; title: string; blocks: StoryBlock[] }[]
  end: { title: string; buttons: { label: string; href?: string; link?: string }[] }
}

export interface TourStop {
  title: string
  text: string
  /** Percent across and down the tour picture, worked out by tools/build.py tours. */
  x: number
  y: number
  closeup: Picture
}

/** A build's tour, from data/generated/tours.json (tools/build.py tours writes it from tools/tours.json). */
export interface Tour {
  image: Picture
  /** The machine's box on the picture, [left, top, right, bottom] as fractions: a phone shows only that much. */
  box?: [number, number, number, number]
  stops: TourStop[]
}

export interface SoftwareChoice {
  id: string
  /** Added to the frame's address. null: listed, but not loadable yet. */
  params: Record<string, string> | null
  unavailable?: string
}

export interface Build {
  id: string
  name: string
  /** What the name stands for, as the docs' data/systems.json gives it. */
  fullName: string
  line: string
  blurb: string
  links: { repo: string; docs: string; buildGuide: string; boardFiles: string; tindie: string }
  photo: Picture
  /** From data/generated/tours.json, not the build's own file. */
  tour: Tour
  ports: { items: { name: string; text: string }[]; diagram: Picture }
  assembly: { image: Picture }
  emulation: {
    /** A key of emulators.json, or "" for none. */
    emulator: string
    params: Record<string, string>
    caption: string
    note: string
    software: SoftwareChoice[]
  }
  /** The Games and cartridges paragraph; "" hides the section. */
  carts: string
}

export interface Emulator {
  name: string
  repo: string
  web: string
  embed: string
  params: Record<string, string>
}

export interface Release {
  version: string | null
  page: string
  mac: string
  windows: string
  linux: string
  deb: string
  resolved: boolean
}

export interface Software {
  name: string
  kind: string
  line: string
}

export interface Game {
  name: string
  kind: string
  line: string
  software: string
  link: { label: string; url: string }
  art: Picture
}

/** Cuts a paragraph at its [label](address) links and *italics*. */
export function pieces(text: string): { text: string; href?: string; em?: boolean }[] {
  return text
    .split(/(\[[^\]]+\]\([^)]+\)|\*[^*]+\*)/)
    .filter(Boolean)
    .map((part) => {
      const link = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(part)
      if (link) return { text: link[1]!, href: link[2]! }
      return /^\*[^*]+\*$/.test(part) ? { text: part.slice(1, -1), em: true } : { text: part }
    })
}

/** Puts values into a line of copy: fill('Stop {n}', { n: 2 }) is 'Stop 2'. */
export function fill(text: string, values: Record<string, string | number>): string {
  return text.replace(/\{(\w+)\}/g, (whole, key) => (key in values ? String(values[key]) : whole))
}
