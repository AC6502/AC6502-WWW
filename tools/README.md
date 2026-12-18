# The render tools

The tools in this folder make the pictures [ac6502.org](https://ac6502.org) shows: the renders, the tour, the
exploded views and the ports diagrams, all from the machines' own KiCad repositories. The site itself is in
[`site/`](../site/README.md), and the [README](../README.md) says what is where.

## The renders

Each machine's pictures come from one 3D model of it, put together by a script
from the machine's own repository: its boards as KiCad exports them; its plate,
top and printed parts from their data; and the nylon hardware and cables the
build uses. The stills, the points on the tour and any model a visitor can turn
are all made from that one model, so they can't disagree.

**The KiCad repositories are the source.** This repository reads AC6502-ACE,
AC6502-COB, AC6502-DEV, AC6502-KIM and AC6502-VCS, cloned beside this repository, in
the same folder (`../AC6502-ACE` from the top of this repository). It records the commit of each that a picture was made from, and it never
copies a board, a plate or a part.

**What lives here and what stays with the boards.** A 3D model that a board's
footprint uses (a chip, a keycap, a jumper shunt, a memory card) stays in the
KiCad repository, because the board's own images and STEP file show it.
Anything that only makes a picture lives here: the hardware's and the cables'
models, and where each piece sits for the camera.

**What is tracked:** the tools in `tools/` and the data they read, and what the
site serves (the pictures' web copies, the tours' data, the ports diagrams). Everything the tools make goes in `work/`, is made again when
needed, and is never committed.

## The tools

One command, run from the top of the repository:

```sh
python3 tools/build.py list                  # what there is to build
python3 tools/build.py hardware              # the nylon hardware and rubber feet, one STEP each, into work/hardware/
python3 tools/build.py cables                # every modelled cable, into work/cables/
python3 tools/build.py previews --out DIR    # a 3/4 view and a top view of each build that has cables
python3 tools/build.py check                 # the hardware against the mounting and enclosure base drawings, the printed parts
                                             # the tops call for, and the cables' fit
python3 tools/build.py assemble ACE          # the ACE as one 3D model, work/assembly/ACE/ACE.glb, and which of its parts changed
python3 tools/build.py cameras ACE           # its cameras again, after tools/cameras.json changes
python3 tools/build.py closeups ACE          # the tour's close-ups of the ACE, one for each stop, into work/closeups/ACE/: those
                                             # not rendered yet or whose camera changed (--all renders every one)
python3 tools/build.py closeups COB --stops video
                                             # just the COB's Video close-up, again
python3 tools/build.py closeups COB --option lifted --stops video --out DIR
                                             # a trial: the COB's Video close-up with its option lifted, into DIR/COB/ only
python3 tools/build.py tours --preview DIR   # the page's tour: every stop of tools/tours.json placed on its build's top still
python3 tools/build.py pictures exploded     # each build taken apart, and `pictures cart` the cart in its shell, into work/stills/
python3 tools/build.py ports                 # each build's ports diagram, into site/public/img/ports/
```

`assemble` takes ACE, COB, DEV, KIM and VCS, the one build each machine's page shows (the ACE Board 1.1; the COB on
plain Backplanes with its ten cards and the Keyboard Helper; the DEV Board with a Backplane; the KIM Board 1.1; the
VCS Board with its two GPIO Helpers and a cart), or all five with no name.

`build.py previews COB` and `build.py cables "COB bus ribbon"` make one build's
or one cable's only. `check` exits with 1 on any fault, and `check hardware`,
`check printed` or `check cables` runs one part.

**It borrows forge's own tools.** The plates, the boards'
measured data, the printed parts and the tops are all read by the tools in
[AC6502-FORGE](https://github.com/AC6502/AC6502-FORGE)'s `cad/`, so this repository
imports those rather than keep a second copy that could drift: clone it beside
the KiCad repositories. It runs under AC6502-FORGE's Python environment, which has build123d
for the 3D models: `build.py` starts itself again under that Python when it is
run with another. Build the environment once, in AC6502-FORGE, with
`zsh core/setup.sh`. `tools/repos.py` is the one place that says where
the KiCad repositories and that environment are.

**Every folder of results says what it was made from.** Each folder `build.py`
writes into gets a `sources.json`: the files it made, and the commit of each
KiCad repository and of this one, with whether its working tree had changes.

**What to render again after a board changes.** Ask the model, not the repositories: `build.py assemble ACE`, about a
minute a build, makes the ACE's model again and compares it with the one its pictures were made from, part by part. If
nothing differs, it keeps the old model and every picture stands, however many files were reworded, renamed or
exported again. If something does, it names the parts, and only the pictures that show one of them need rendering:

| To render again | Command |
|---|---|
| One close-up | `python3 tools/build.py closeups COB --stops video` |
| One still | Blender with `--shots top` (*The renderers*, below) |
| The exploded view, or the cart | `python3 tools/build.py pictures exploded --builds VCS` |

Then `build.py tours COB` puts the COB's tour on the site and leaves the other four as they are. A picture made before
its model last changed is a note there, never a fault: it can't hold up another picture. Once you've seen that a picture
doesn't show the part that changed, `touch` it, and the note goes.

**What's in `tools/`:**

| File | What it does |
|---|---|
| `build.py` | The command above. |
| `repos.py` | Where the KiCad repositories and their Python environment are, and the record of their commits. |
| `hardware.py`, `hardware.json` | The nylon standoffs, screws, nuts and washers and the rubber feet, as 3D models, and where every piece of a plate's builds goes. A piece goes where its hole's stack puts it, the same stack the plate's mounting drawing counts its hardware from (the KiCad repositories' `forge's cad/drawing.py` and `standards.json`), so the model and the drawing can't disagree; the check compares the two piece by piece, in all seven builds. `hardware.json` holds each piece's shape, under the name the drawings give it, and where each printed part's frame sits. |
| `cables.py`, `cables.json` | The cables inside each computer: the survey (every cable of each build, its two ends, where each fact comes from, what has been ruled and what no document says) and a 3D model of each cable the pictures show, made from its ends' measured places and a few steps, so a moved connector moves the cable. |
| `scene.py`, `scene.json` | One build assembled in its plate's frame: its boards, the plate, the tops, the printed parts, the hardware, and what the plate's data doesn't place, from `scene.json`: the four-board KIM's breadboards and its Breadboard Helper; the COB's ten cards in their slots; the keyboard and joysticks in their enclosures on the table; the VCS Board's cart in its shell; and a newer revision of a board than the plate's data names (the KIM Board 1.1). A card stands in its slot the way the pins turn it: its front, where pin 1 of its edge is, to the slot's row of odd pins. An enclosure gets the hardware its base's drawing counts (`standards.json`'s enclosure stack, through the KiCad repositories' `forge's cad/bases.py`): an M3 × 8 pan head up through the base and the board, its head under the base, so the enclosure stands on the heads; then the standoff, the top and the M3 × 6 pan head. The check compares these with the drawing's count, and faults a counted boss with no hole in the top over it. The printed parts a top's data calls for go in its holes and openings (`top_printed`): a top's data says what each hole is for, and one for a printed part names it ("under the printed Reset Button", "under a printed Button", "the printed D-pad"), so each part is found by that name, beside the board's enclosure or in `CAD/Parts`, centered on its hole as the top is cut, its underside on the switch's measured top. The check faults a part a top names that has no data file or no switch under it, and a part that touches its top or doesn't stand above it. A close-up may need the build changed for its one picture: `load(..., variant)` lifts cards out of their slots or leaves boards out. The cables are fitted against the build, and the previews show it. |
| `preview.py` | A quick picture of one build, rendered by KiCad, to check that the pieces land. It isn't the landing page's look. |
| `stepfile.py` | Writes a STEP file in which a shape used many times is stored once. |
| `assemble.py` | One build as one 3D model, a GLB, every part a named node: the boards as KiCad exports them (with their parts, pads, black mask and white silkscreen), the plate's layers, the tops, the printed parts, the enclosures, the cart's shell, the video adapter, the hardware and the cables, all placed as `scene.py` places them. Beside it, `cameras.json` (the shots framed on it) and, for every build, `studio.hdr` (the light). All five machines. A variant of a build for one picture (a COB card lifted out of its slot or left alone in its Backplane, the build taken apart, or one cart alone with its label laid on) is kept in `work/assembly/<BUILD>/variants/`, made once and again only when the build's model changed (`variant_glb`); after changing how a variant is made, delete its folder. |
| `tours.py`, `tours.json` | The landing page's tour: for each build, its stops (a title, the parts each points at by board and reference, a sentence or two), and the tool that places each stop's point on the build's top still from the boards' measured data, through the camera the still was rendered with (an orthographic view straight down, so a part's place on the plan is its place on the picture). It writes `site/data/generated/tours.json`, the site's only copy of the tour, and the stills' web copies into `site/public/img/tour/`. It faults, leaving that build's tour as it was, on a board, reference or zone the build hasn't, a point that lands off the machine, two points too close to press at the width the page shows the picture, and a still that doesn't match its camera. `--preview DIR` draws each still with its points, the outlines of their parts and their titles, and a contact sheet, to check them by eye. Each stop's close-up, the picture its panel shows, is framed from the same data: `build.py closeups` frames a camera on each stop's parts (or on the few parts a stop's `closeup` names, for a stop that spreads too wide, such as a whole keyboard), from the one direction the close-up shot in `cameras.json` gives, and renders them all with Blender; `build.py tours` puts them into the site with their web copies, and faults a close-up with no alt and one rendered through a camera its parts no longer give. A stop's `closeup` may give its own `azimuth` and `elevation` in place of that direction, for a card standing in a slot: its parts face one side, and the camera must look at that face (the COB's cards face right, so their close-ups are seen from the front right). Every close-up camera is checked against the studio's softboxes as a clear top mirrors them: rays across its whole frame, reflected off the flat top, must miss every softbox in `look.json`, and `build.py tours` faults one that doesn't and notes each one's margin. A stop's `closeup` may also give `options`, other close-ups of the stop, and name the one it uses (`option`): the COB's card stops give `lifted` (the card raised out of its slot until its parts clear the card in front, which `lift_needed` checks) and `alone` (the other cards of its Backplane left out), each rendered from a variant of the build, and use `lifted`. Every option's camera is checked whether it's used or not, a changed option makes its close-up out of date, and `build.py closeups --option` renders one as a trial, never over a close-up. With `--preview`, a sheet of each build's close-ups too. |
| `ports.py`, `ports.json` | Each build's ports diagram: the build drawn from above, to scale, from the boards' measured data, each port it uses filled in and joined by a line to a tile for what plugs into it (the icons drawn in the style of the cartridge symbols), every diagram at the same scale. `ports.json` names each build's ports, the part or video adapter each is, and its icon. |
| `cameras.json` | The camera set every build is shot with: top (orthographic, straight down, the tour's base), three-quarter (front right, a little above, the product shot), exploded (the same direction, for a build taken apart) and back (level, from behind, the ports). Its `pictures` are the page's pictures made from a variant of a build: `exploded`, each level of the build lifted straight up clear of the one below in the order it goes together, and `cart`, the VCS's cart alone in its shell with its label on. Each shot gives only its size, its direction and lens, and the share of the frame the build fills; `assemble.py` frames it on each build's own bounds, its cables left out, so the five sit alike, each centered with the same margins; the camera moves back only if a cable would leave the picture. The close-up shot is framed the same way, but on one tour stop's parts instead of the whole build (`tours.py`), and a stop may turn it to look at a card's parts (`tours.json`). |
| `look.json` | How the renders look: the materials of the parts that aren't from KiCad (the opaque and clear acrylic, nylon, rubber, printed parts), how KiCad's part colors are made into metal or plastic, and the studio's softboxes. The clear acrylic's `frost` (0 for now) roughens its reflection and scatters a little of the light through it, so a top reads as there; `render_blender.py --frost F` renders a trial at another amount. Its `edges` (`round`, the owner's pick from the trial renders, 2026-12-06) makes the top's cut sides show as a real sheet's do: `walls` makes the side walls of the outline and the openings refractive, tinted glass, and `round` rounds the corner between face and wall as well, so each edge catches a highlight, and `pipe` carries the light that enters a wall along the sheet between its faces, as a real sheet does; `render_blender.py --edges` renders a trial, and `--border` renders just a box of a shot. |
| `render_blender.py`, `render_mitsuba.py`, `render_three.mjs` with `render_three_page.js`, `composite.py` | The renderers, each rendering a build's GLB with the same light and cameras: Blender's Cycles (the one the stills are made with), Mitsuba 3, and three.js with three-gpu-pathtracer in headless Chromium. `composite.py` puts the shadow under the machine for the two with no shadow catcher. Their setup is below. |

## The renderers

Three renderers were tried for the stills, and Blender's was chosen; the other two are kept for comparison. Each renders a build's GLB, as `build.py assemble` leaves it, with
the same light (`work/assembly/studio.hdr`) and the same cameras (`work/assembly/<BUILD>/cameras.json`), into
`work/renders/<BUILD>/` or `--out DIR`, as RGBA PNGs of the machine and its shadow on transparent:

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b -P tools/render_blender.py -- ACE --samples 512
work/render-venv/bin/python tools/render_mitsuba.py ACE --spp 512
node tools/render_three.mjs ACE --spp 512 --denoise yes
```

The stills for the page are Blender's, made into `work/stills/BUILD/`:
`Blender -b -P tools/render_blender.py -- BUILD --samples 512 --out work/stills/BUILD --name BUILD`, about seven minutes a
build on this Mac. The shadow fades out at each still's edge (`composite.py`'s `edge_fade`), so none ends in a line.
In every picture the right audio jack is red and the cards' labels face up. A full render, every still and every
close-up of the five builds, takes about 80 minutes on this Mac.

`--shots top,three-quarter,back` names the shots (`cameras.json`), `--scale 0.4` renders smaller for a quick look. The close-ups are
rendered by the same script through `build.py closeups`, about a minute and a half each on this Mac, nine minutes a build. What they need, none of
it tracked: Blender in `/Applications`; for Mitsuba a Python environment, `work/render-venv`
(`python3.12 -m venv work/render-venv && work/render-venv/bin/pip install mitsuba numpy pillow`), which `render_three.mjs`
uses for its last step too; for three.js the packages in `work/render-node`
(`npm install three three-gpu-pathtracer three-mesh-bvh playwright esbuild oidn-webgpu oidn-weights` there) and a
Chromium that Playwright has downloaded.

## The README pictures

The picture at the top of each KiCad repository's README, `Images/6502-XXX.png` (`Images/6502-ACE.png` and so on), is
the build's top still, `work/stills/<BUILD>/<BUILD>-top.png`, flattened on `#0a0a0a` and scaled to 1280 × 960. Its
caption, in italics under it, names the revisions it shows.

## The DOCS' pictures

The new DOCS site shows these renders too. It has copies of the tour, its points, the port drawings, the three-quarter
renders and the cartridges' pictures, so copy them there after making new ones. Its pictures of the keyboards and the keypad are cut from
`work/stills/<BUILD>/<BUILD>-top.png`: run `npm run photos` in AC6502-DOCS after a new top still.

## The cables

**A ribbon is made from steps.** `cables.json` gives each modelled ribbon its
plugs in order along the cable, and between them where it goes: straight on to
a coordinate, or a flat fold, the way a ribbon turns a corner, at 45° with the
rest of the ribbon laid over itself. At each plug the ribbon lies folded back
over the plug's top and leaves it one way, which the step names: down past the
header's shroud and round the board's edge to the plate; out level until it is
past a line, then down; up out of the top's opening and over the acrylic; or
only along the plug's top, for a header standing on a card. A plug between the
two ends is crimped through: the ribbon comes in by one layer and goes out by
the other. Every corner that isn't a fold is a bend round the ribbon's width,
and a bend round a board's edge has the edge at its center, so the ribbon
clears it. The docstring of `cables.py` says the same in more detail.

**Wire 1 is checked against pin 1.** Each wire's color comes from the ribbon's
color scheme in order from wire 1, which is crimped onto pin 1 at the first
plug. At every other plug `cables.py` checks that wire 1 arrives at pin 1's end
of the header, and says so when the route as drawn would bring it to the far
end: a fold turns the ribbon over, so it changes which side wire 1 is on.

**Every cable is fitted.** `build.py check cables` builds each cable as one
strip its full width, with its plugs, and everything near it in its build as
solids: the plate, the boards, their parts' measured shapes, the tops, the
hardware, the printed parts, the breadboards, the enclosures and the build's
other cables. Any overlap of more than 0.01 mm³ is a fault. A plug isn't fitted
against the header it sits in, nor a DB-25 hood against the connector it fits
over.

**Why a ribbon's file is the size it is.** A ribbon's wires are the same shape
moved across the ribbon, so `stepfile.py` stores a wire's shape once and places
it once for each wire. But a STEP file's color belongs to a stored shape:
OpenCASCADE, which writes these files, writes a color for a stored shape and
none for one placement of it, and KiCad shows nothing else. So a rainbow ribbon
stores its wire ten times, once in each color, and places each copy four times
for 40 ways. Each copy is one solid, its straight pieces and bends fused, and
its cross-section is an ellipse the pitch wide and the ribbon's thickness, which
looks like a ribbon's ridges and keeps the file small.
