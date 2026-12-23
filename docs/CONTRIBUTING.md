# Contributing

For anyone changing this repository's files. To run the site on your computer, the [README](../README.md) is all you
need.

## What you need

- For the site: Node.js 22 or newer. [site/README.md](../site/README.md) has the rest.
- For the pictures: AC6502-ACE, AC6502-COB, AC6502-DEV, AC6502-KIM, AC6502-VCS and AC6502-FORGE cloned beside
  this repository, AC6502-FORGE's Python environment, and Blender for the stills.
  [tools/README.md](../tools/README.md) says how to set them up.

## Changing the site

[site/README.md](../site/README.md) is the guide: where the page's words and pictures live, the gallery, the tour, the
emulators and their download buttons, the fonts and deploying. Work in `site/` with `npm run dev`.

## Changing the pictures

[tools/README.md](../tools/README.md) is the guide: every command of `python3 tools/build.py`, what each tool does,
the renderers and the cables. The KiCad repositories are the source: a tool here reads a board, a plate or a part
from them and never copies one. Confirm a change with a small render (a crop, one close-up, one build, or fewer
samples) before rendering the full set, which takes about 80 minutes. After a change to a board or a part, run
`python3 tools/build.py assemble` on its build first: it names the parts that differ, and only the pictures that show
one of them need rendering again.

## Files you don't edit by hand

| Files | Made by |
|---|---|
| `site/data/generated/tours.json`, `site/public/img/tour/` | `python3 tools/build.py tours` |
| `site/public/img/ports/` | `python3 tools/build.py ports` |
| The pictures' web copies in `site/public/img/` | `npm run images` and `npm run gallery` in `site/` ([site/README.md](../site/README.md#pictures)) |
| `site/data/generated/releases.json` | `npm run releases` in `site/`, before every `dev`, `build` and `generate`; not committed |
| `work/` | the tools; never committed |

## Checks

For the site, from `site/`:

```sh
npm run generate   # the site builds, into .output/public/
npm run links      # every link in .output/public/ and every web address in data/ answers
```

The workflow `.github/workflows/site.yml` builds the site on every push and pull request.

For the pictures, from the top of the repository:

```sh
python3 tools/build.py check   # the hardware against the base drawings, the printed parts the tops call for, and the cables' fit
python3 tools/build.py tours   # the tour's points land on their parts, and each picture matches its camera
```

## Conventions

- **Pushing to `main` publishes the site** at [ac6502.org](https://ac6502.org).
- US English, and the names: AC6502 (the family), A.C. Wright (the author), A.C. Wright Design (the copyright holder).

## Sending a change

Open a pull request, one change to a pull request. For a change to the page, say which builds it touches; for a
change to the pictures, say which you rendered again.
