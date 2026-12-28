# The AC6502 landing page

This folder is the website at `ac6502.org`: one page about the five AC6502
machines, the ACE, the COB, the DEV, the KIM and the VCS, and a page at `/story` about
how they came to be. A menu near the top
switches the whole page between the five builds. Each build also has its own
address (`/ace`, `/cob`, `/dev`, `/kim`, `/vcs`), so a shared link opens on
that build; `/` opens on the ACE.

The site is built with [Nuxt](https://nuxt.com) and
[Tailwind CSS](https://tailwindcss.com), and `nuxt generate` writes every
address as a finished HTML file. GitHub Pages serves those files as they are:
there is no server code, and a reader needs no JavaScript to read the page.
JavaScript only adds the switching, the tour's points and the emulator.

## Running the site on your computer

You need Node.js 22 or newer. From this folder:

```sh
npm install        # once, and again after package.json changes
npm run dev        # a live copy at http://localhost:3000 that reloads as you edit
```

To build the finished files and look at them the way GitHub Pages will serve
them:

```sh
npm run generate   # writes the site to .output/public/
npm run preview    # serves .output/public/ at http://localhost:3000
npm run links      # checks every link in .output/public/ and every web address in data/
```

`npm run links` fails on a path that isn't on the site, a `#name` with no id to
go to, or a web address that doesn't answer. It lists apart, without failing,
ac6502.org's own addresses while the domain serves nothing, and any page behind
a bot check (Tindie's store), which you open in a browser.

`npm run dev`, `npm run build` and `npm run generate` first look up the
emulators' latest releases (see [The download buttons](#the-download-buttons)).
Without a network connection that lookup prints a warning and the build carries
on.

## Where the words and pictures live

Everything the page shows is in `data/`. The Vue components in
`app/components/` lay the page out and hold no text of their own, so changing
what the page says never means editing a component.

| File | What it holds |
|---|---|
| `data/site.json` | The site's name and address, the builds in the order the menu shows them, the build `/` opens on, and the footer |
| `data/page.json` | Every heading, button label and line that isn't about one build: the opening line, each section's title and introduction |
| `data/links.json` | Links used across the page: GitHub, the documentation, the Tindie store, Discord |
| `data/builds/ace.json` and the other four | One build each: its name, tagline, the paragraph about what you can do with it, its links, ports, Emulation settings and software, and its cartridge paragraph |
| `data/generated/tours.json` | Each build's tour: its picture and its stops, with their titles, sentences and close-ups. Written by a script from `tools/tours.json`, never edited here: see [The tour](#the-tour) |
| `data/software.json` | Every program the Emulation section can load: its name, kind and one line |
| `data/emulators.json` | The two emulators: where each is hosted, and the parameters every frame of it gets |
| `data/games.json` | The cards under Games and demos |
| `data/carts.json` | The three cartridge boards at the top of Games and cartridges |
| `data/gallery.json` | The photos in the row at the top of every build's page: see [The gallery](#the-gallery) |
| `data/story.json` | The page at `/story`: its sections, each a list of paragraphs and pictures, in order. It says at the top how each kind is written. Its own pictures are in `public/img/story/`, and it can show a gallery photo by its `id` |

Some lines contain a word in braces, such as `{name}`. The page puts the
chosen build's name there; `page.json` lists each one at the top.

**An empty value hides what uses it.** Discord's link in `links.json` is empty,
so neither Discord button shows; fill it in and both appear. The same goes for
a build's Tindie link (the "Boards on Tindie" line), a build's `emulator` (the
DEV has none, so it has no Emulate button and no downloads) and a build's
`carts` paragraph (the KIM's is empty, so its page has no Games and cartridges
section and no Carts link in the header).

**A line not written yet goes in square brackets,** so a search of the `data/`
folder for `[` finds every one. None is left.

## Pictures

Every picture is an entry in a data file, so putting in a new picture is
a change to that entry and nothing else. An entry looks like this:

```json
"photo": {
  "file": "builds/ace-render",
  "widths": [640, 1280],
  "width": 1280,
  "height": 853,
  "alt": "The ACE, a single-board computer with a built-in keyboard"
}
```

- `file` is where the picture is under `public/img/`, without its width or
  extension. The page loads `public/img/builds/ace-render-640.webp` or
  `-1280.webp`, whichever suits the screen.
- `alt` describes the picture for someone who can't see it.
- `placeholder`, when there is one, marks a stand-in. On a picture that has a
  `file`, it is printed under the picture. On one with an empty `file`, the page draws a striped box
  with the `placeholder` text written in it. That is how the renders still to
  come (the close-ups of the tours not yet rendered, the exploded view, the
  Cart Shell, the label art) appear today.

**To put a new picture in**, make its web copies with the image script, then
paste what it prints into the entry:

```sh
npm run images -- ~/Pictures/ace-render.png builds/ace-render 640,1280
```

That writes `public/img/builds/ace-render-640.webp` and `-1280.webp`
and prints the `file`, `widths`, `width` and `height`. Put those into the entry,
check the `alt` still describes the picture, and delete the `placeholder` line.
Delete the old copies under `public/img/` once nothing uses them.
Keep your original somewhere of your own: only the web copies are tracked here.

The widths to ask for: 640,1280 for the large pictures (the builds' renders, the
exploded view), and 450,900 for the small ones (the cartridge boards, the label
art). The tour's pictures are made with the tour (below), at 800,1600, and
its close-ups at 600,1200.

### The machines' pictures

Each build's picture at the top of the page, on its card in The family, and in
the link preview when the page is shared, is its `photo`: the build's
three-quarter render (`builds/<build>-render`), made from `work/stills/` at the
top of the repository. A render isn't marked as a stand-in: it is an exact
picture of the build. The page shows it whole, in a 5:4 frame on black: a long
build such as the COB has black above and below it, which runs into the frame's
own with no edge.

### The gallery

The row of photos under each build's text and picture is `data/gallery.json`, in
the order the row shows them. It is the same row for every build. A photo opens
larger over the page, with its `title`, `date` and `text` under it; change those
words in the file. Its `alt` describes it for someone who can't see it.

To add a photo, make its pictures with the gallery script:

```sh
npm run gallery -- ~/Pictures/kim.jpg kim-from-above
npm run gallery -- ~/Pictures/kim.jpg kim-from-above --thumb 65,40,80
```

That writes the photo at two sizes and its square thumbnail at two into
`public/img/gallery/`, and adds the photo at the end of the file, with its words
to write in square brackets. Move the entry to put the photo elsewhere in the
row. Run it again with the same name to change the picture: the words and the
place stay.

`--thumb` chooses the square the thumbnail is cut from: how far across and down
the photo its center is, and how large it is, each in percent (100 is the
largest square that fits). Without it, the thumbnail is the middle of the photo.

- **At least 1600 px on the longer side.** Keep the original somewhere of your
  own: only the web copies are tracked here. They carry no location or camera
  data.
- **Look at what else is in the photo,** a computer's screen above all, before it
  goes on the page.
- To take a photo out, delete its entry and its four files.

### The tour

Each build's tour is its render from straight above with five or six numbered
points on it, and its points are never placed by hand. The tour is written in
`tools/tours.json`, at the top of the repository: for each stop, its title,
its sentence, and the parts it points at, named by board and reference (`U1`
on the ACE Board). `python3 tools/build.py tours`, run from the top of the
repository, works out where each part lands on the render from the boards'
own data and the camera the render was made with, and writes the stops, with
each point's `x` and `y` in percent across and down the picture, into
`data/generated/tours.json`. It also makes the picture's web copies, into
`public/img/tour/`.

Each stop's panel shows a close-up of its parts. Its camera isn't placed by
hand either: it is framed on the stop's parts, from the same data, all from
the one direction unless a stop gives its own (below), so the close-ups look
the same way at their parts. A stop
whose parts spread too wide for a close-up, such as the ACE's keyboard, names
a few of them under its `closeup` (`"parts"`, in the same form as the
stop's), and the close-up is framed on those; its point stays where it was.
A card standing in a slot has its parts on one face, so its stop's `closeup`
can also give an `azimuth` and an `elevation` to look at that face, as the
COB's cards are seen from the front right.
`python3 tools/build.py closeups ACE` renders the ACE's (about a minute and a half
each), and `build.py tours` then makes their web copies into
`public/img/tour/` (`ace-video-1200.webp` and so on) and puts each into its
stop, with the `alt` that `tools/tours.json` gives it under the stop's
`closeup`. A stop with no close-up rendered yet shows the striped box.

So to change a title or a sentence, or to point a stop at another part, edit
`tools/tours.json` and run the script again. It needs the KiCad repositories
and their Python environment ([tools/README.md](../tools/README.md) says how), so its output is
tracked here and the site's build only reads it. The script leaves a
build's tour as it was when a part it's given doesn't exist, when two points would be too
close to press on a large screen, or when a point lands off the machine. It
also refuses a close-up with no `alt`, and one rendered before its stop's
parts moved or the stop changed which parts it names: render the close-ups
again.

## The emulators

Nothing from an emulator loads until the reader presses Power on. Then the page
frames the emulator's `embed.html`: the AC6502 Emulator for the ACE, the COB
and the VCS, and the KIMulator for the KIM. The address of that frame is built
from three sets of parameters, each overriding the one before:

1. the emulator's own, in `data/emulators.json` (`muted=0`, so the first click
   in the frame turns the sound on);
2. the build's, in its file under `emulation.params` (the ACE asks for the
   `picovdp` video card, the COB and the VCS for the `tms9918a`);
3. the chosen program's, in the build's `emulation.software` list (a cartridge
   with `cart`, a program with `prg` and `autotype`, a KIM program with `bin`,
   `keys`, `breadboard` and `panels`).

Each parameter is one the emulator documents: see `docs/EMBEDDING.md` in
[AC6502-EMULATOR](https://github.com/AC6502/AC6502-EMULATOR/blob/main/docs/EMBEDDING.md)
and [AC6502-KIMULATOR](https://github.com/AC6502/AC6502-KIMULATOR/blob/main/docs/EMBEDDING.md).
A program the emulator fetches must be at an `https://` address that allows
other sites to read it. Files on `raw.githubusercontent.com` do, which is why
the programs are loaded from there.

A program whose `params` is `null` is listed but can't be loaded yet; its
`unavailable` line is shown in place of the Power on button. None is like that today.

To add a program to a build's menu, give it an entry in `data/software.json`
and add `{ "id": "…", "params": { … } }` to the build's `emulation.software`.
To give a game a Play button, set its `software` in `data/games.json` to that
id: the button shows on every build whose menu can load it.

### The download buttons

`scripts/releases.mjs` asks the GitHub API for the latest release of each
emulator in `data/emulators.json` and writes `data/generated/releases.json`,
which is not tracked. The buttons then link straight to that release's files:
the `.dmg` for macOS, the `.exe` for Windows, the `.AppImage` for Linux, and the
`.deb` in the line under them, with the version number. When the lookup fails
(no network, a rate limit, a release without one of the files), each button
links to the emulator's latest-release page on GitHub instead, and the version
is left out. A `GITHUB_TOKEN` in the environment raises the rate limit; the
workflow sets one.

## Fonts

Headings, buttons and the menu are set in Bebas Neue, and paragraphs in Inter.
Both are served from this site, never from a font service. Bebas Neue is
`public/fonts/BebasNeue-Regular.woff2`, with its license beside it in
`public/fonts/OFL.txt`; it is the same file the KiCad repositories' logo
generator uses. Inter comes from the `@fontsource/inter` package, which Nuxt
copies into the build.

## Search engines

Every address is written with its own title, description, canonical address
and Open Graph tags, which the page works out from the build's name, tagline
and paragraph in its data file. `/` uses the title and description in
`data/site.json`. `nuxt generate` also writes `sitemap.xml` and `robots.txt`
(`server/routes/`).

## Deploying

The workflow `.github/workflows/site.yml`, at the top of the repository, builds
the site on every push and pull request, so a build that breaks shows before it
is merged, and deploys it to GitHub Pages from every push to `main`. Actions →
Site → Run workflow deploys it by hand. The repository's Settings → Pages has
the source set to GitHub Actions, the custom domain `ac6502.org`, and HTTPS
enforced; `www.ac6502.org` redirects to it.

The site expects to be served from the root of its domain. Each build's page is
written as a file of its own (`ace.html`), which GitHub Pages serves at `/ace`
without adding a slash.

## Layout of this folder

```
site/
  app/
    pages/[[build]].vue   the page, for / and for every build's address
    pages/story.vue       the story, at /story
    components/           one component a section
    composables/          reading data/, picture attributes, arrow-key menus
    router.options.ts     switching builds keeps the scroll position
    assets/css/main.css   Tailwind, the fonts and the shared button styles
  data/                   everything the page says and shows
  public/                 fonts, pictures and the icons, served as they are: favicon.ico and
                          apple-touch-icon.png are the Emulator's 6502 icon (AC6502-EMULATOR build/6502.png)
  scripts/
    images.mjs            makes a picture's web copies
    gallery.mjs           puts a photo in the gallery
    releases.mjs          looks up the emulators' latest releases
  server/routes/          sitemap.xml and robots.txt
  nuxt.config.ts
```

## Author

A.C. Wright

## License

[MIT](../LICENSE), © A.C. Wright Design. Bebas Neue is under the SIL Open Font
License (`public/fonts/OFL.txt`), and so is Inter.
