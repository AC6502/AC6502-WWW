# 6502-WWW

The landing page for the AC6502 family of 65C02 computers, to be published at
`ac6502.org`, and the pictures it shows of the five machines: the ACE, the COB,
the DEV, the KIM and the VCS.

The page isn't written yet. This repository starts with what the page needs
first: the renders.

## The renders

Each machine's pictures come from one 3D model of it, put together by a script
from the machine's own repository: its boards as KiCad exports them; its plate,
top and printed parts from their data; and the nylon hardware and cables the
build uses. The stills, the points on the tour and any model a visitor can turn
are all made from that one model, so they can't disagree.

**The KiCad repositories are the source.** This repository reads 6502-ACE,
6502-COB, 6502-DEV, 6502-KIM and 6502-VCS, cloned side by side in a `Kicad`
folder beside this repository's parent folder (`../../Kicad/6502-ACE` from
here). It records the commit of each that a picture was made from, and it never
copies a board, a plate or a part.

**What lives here and what stays with the boards.** A 3D model that a board's
footprint uses (a chip, a keycap, a jumper shunt, a memory card) stays in the
KiCad repository, because the board's own images and STEP file show it.
Anything that only makes a picture lives here: the hardware's and the cables'
models, and where each piece sits for the camera.

**Only what the site serves is tracked:** web-sized stills, small models and
the tours' data. The assembled models in between go in `work/`, are rebuilt
when needed, and are never committed.

## Author

A.C. Wright

## License

[MIT](LICENSE).
