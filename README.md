AC6502-WWW
==========

The source of [ac6502.org](https://ac6502.org), the website of the AC6502 family of 65C02 computers, and the tools
that make the pictures it shows of the five machines: the ACE, the COB, the DEV, the KIM and the VCS. This README is
for changing the site or its pictures.

**[Website](https://ac6502.org)** · **[Docs](https://docs.ac6502.org/)** · **[Run it](#run-the-site)**

## What's here

- **[`site/`](site/README.md)** is the website: one page, with an address for each build, built with Nuxt and
  published to GitHub Pages from every push to `main`.
- **[`tools/`](tools/README.md)** makes the pictures: the renders, the tour, the exploded views and the ports
  diagrams, all from the machines' own KiCad repositories.

## Run the site

You need Node.js 22 or newer. From `site/`:

```sh
npm install        # once, and again after package.json changes
npm run dev        # a live copy at http://localhost:3000 that reloads as you edit
```

[site/README.md](site/README.md) has the rest: building the finished files, checking the links, where the page's
words and pictures live, the tour, the emulators, and deploying.

## Make the pictures

The pictures come from one 3D model of each machine, put together from its own KiCad repository, and are made by
one command, `python3 tools/build.py`. It reads AC6502-ACE, AC6502-COB, AC6502-DEV, AC6502-KIM and AC6502-VCS,
cloned beside this repository, in the same folder (`../AC6502-ACE` from here). It uses the CAD tools in AC6502-FORGE,
cloned there too, and runs under its Python environment. [tools/README.md](tools/README.md) says how to set that up,
every command, what each tool does, the renderers and the cables.

## More in this repository

- **[docs/CONTRIBUTING.md](docs/CONTRIBUTING.md):** what a change needs, the files the tools make, and the checks for
  the site and the pictures.

AC6502 is a family of five 65C02 computers: see [ac6502.org](https://ac6502.org) and
[the family in the docs](https://docs.ac6502.org/family/).

## Author

A.C. Wright

## License

[MIT](LICENSE).
