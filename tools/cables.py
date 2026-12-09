"""The cables inside each computer: the survey, a 3D model of each cable from its ends and its route, and its fit.
The survey and every number are cables.json's. Needs build123d (repos.use_venv).

  cables.py                    every cable, as cables.json has it, and each modelled one's ends and length
  cables.py --fit              each modelled cable built as solids with everything near it: the overlaps, in mm³
  make(c, folder)              one cable's model, gzipped STEP in its build's frame (tools/scene.py), into folder
  route(c)                     the cable's path, its wires' places and its plugs, in its build's frame

A cable is made from its ends' measured places and a few steps, so a moved connector moves the cable. Three kinds:

- A ribbon ('ribbon 1.27'): its wires side by side, each an oval the pitch wide and the kind's thickness (an ellipse,
  which keeps the file half the size of a slot's straight sides and round ends, and looks the same),
  coloured by its scheme from wire 1, the wire on pin 1, and an IDC plug in each box header, its key on the
  even-numbered pins' side, where the header's notch is. Its route is a list of steps:
    plug      a box header the ribbon is crimped into. The first and the last are its ends; one between is a plug
              crimped through, the ribbon going on through it uncut. The ribbon is crimped between the plug's body
              and its cover, comes out of the far side, folds back over the cover and leaves from under the strain
              relief, above the board's top (the owner's cables, 2026-12-09). leave is the way it leaves, how
              ('mode') one of: under, over the top's edge and down round the board's edge on the kind's drape, to
              the plate (at a plug crimped through, the ribbon going on through leaves under the top and curves
              down closer to the board's edge, the kind's apart inside the folded one, so the two read apart);
              drop, level until past a line (past: x, or y on the plate's plan), then straight down; over, up a
              little and over the top; flat, out along the plug's top only, not folded (a header standing on a
              card).
    to        straight on, or round a corner, to where x, y or z is the given value (plan coordinates).
    fold      a flat fold, the way a ribbon turns a corner: at 45°, the rest of the ribbon laid over itself, turning
              towards the given way, which must be across the ribbon; at the given coordinate along the way it
              goes, or, with none, where it lines up with the next plug.
  Every corner that isn't a fold is a bend about the ribbon's width, of radius bend (at a plug's top, the least the
  thickness allows), and a bend round an edge has the edge at its centre, so the ribbon clears it.
- A flat flexible cable ('ffc 0.5'): one thin strip with a stiffener at each end, from the pico9918's socket to its
  video adapter's, level, then down into the adapter's (the pilot's route, unchanged).
- A round cable ('db-25'): a black round cable along the given points, its bends of radius bend, with a DB-25 hood
  on each end's connector.

Every wire's model is made once for each colour and placed as often as that colour comes (tools/stepfile.py), so a
40-way ribbon is ten wires' geometry, not forty.

The fit (--fit) builds the cable as one strip its full width, its plugs, and everything of its build near it
(tools/scene.py: the plate, the boards, their parts' measured shapes, the tops, the hardware, the printed parts,
breadboards and enclosures, and the build's other cables) and gives every overlap of more than 0.01 mm³. A plug isn't
fitted against its own header, which it sits in; an FFC's overlap with its own two sockets is listed apart.
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repos
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, 'cables.json')))
def _linear(c):
    """A colour as it's seen (sRGB, as cables.json gives it) as the linear RGB a model's material takes."""
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


COLOURS = {k: _linear(v) for k, v in DATA['colours'].items()}
TOUCH = 0.01        # mm³: less than this is touching
CLEAR = 0.1         # mm between the ribbon and what it lies on or wraps round
DIRS = {'east': (1, 0, 0), 'west': (-1, 0, 0), 'back': (0, 1, 0), 'front': (0, -1, 0), 'up': (0, 0, 1), 'down': (0, 0, -1)}
DIRS.update(right=DIRS['east'], left=DIRS['west'])


def add(a, b): return tuple(x + y for x, y in zip(a, b))
def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def mul(a, k): return tuple(x * k for x in a)
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def norm(a): return math.sqrt(dot(a, a))
def unit(a): return mul(a, 1 / norm(a))


def cables(repo=None):
    return [c for c in DATA['cables'] if repo is None or c['repo'] == repo]


def cable(cid):
    for c in DATA['cables']:
        if c['id'] == cid:
            return c
    raise SystemExit(f'cables.json: no cable {cid!r}')


_scenes = {}


def scene_of(c):
    import scene
    m = c['model']
    k = (c['repo'], m['plate'], m['build'])
    if k not in _scenes:
        _scenes[k] = scene.load(*k)
    return _scenes[k]


# ---------------------------------------------------------------------------------------------------------------------
# a box header, wherever its board is

class Header:
    def __init__(self, sc, end):
        q = sc.board(end['board'], end.get('n', 1))
        p = q.parts.get(end['ref'])
        if p is None:
            raise SystemExit(f"{q.name} Rev {q.rev} has no {end['ref']}")
        self.q, self.part, self.label = q, p, f"{q.label} {end['ref']}"
        x0, y0, x1, y1 = p['pads']
        self.centre = q.to((x0 + x1) / 2, (y0 + y1) / 2, 0)
        self.out = unit(q.vec(0, 0, 1))
        long = (x1 - x0, 0) if x1 - x0 > y1 - y0 else (0, y1 - y0)
        self.along = unit(q.vec(1 if long[0] else 0, 1 if long[1] else 0, 0))
        p1 = q.to(p['x'], p['y'], 0)
        self.pin1 = 1 if dot(sub(p1, self.centre), self.along) > 0 else -1
        across = unit(cross(self.out, self.along))
        self.even = across if dot(sub(self.centre, p1), across) > 0 else mul(across, -1)
        self.ways = len(p.get('pins') or {}) or round(((y1 - y0 if long[1] else x1 - x0) / 2.54 + 1) * 2)
        bx0, by0, bx1, by1 = p['body']
        self.body = [q.to(x, y, 0) for x in (bx0, bx1) for y in (by0, by1)]
        self.height = p['height']
        self.outline = q.outline()


def _stack(h, t):
    """The IDC plug's layers, as distances out from the header's board along h.out: the body sits in the box header
    up to its shroud's top, the ribbon (t thick) is crimped on it, the cover clamps it; a ribbon folded back lies over
    the cover, and the strain relief clips over that. {'c': the crimped ribbon's middle, 'cover': the cover's top,
    'f': the folded ribbon's middle, 'relief': the strain relief's top}."""
    P = DATA['plug']
    body = h.height                                 # flush with the shroud's top, so the ribbon leaves over it
    c = body + CLEAR + t / 2
    cover = c + t / 2 + CLEAR + P['cover']
    f = cover + CLEAR + t / 2
    return {'body': body, 'c': c, 'cover': cover, 'f': f, 'relief': f + t / 2 + CLEAR + P['relief']}


def _plug_box(h):
    """The IDC plug's length along its header."""
    return h.ways / 2 * 2.54 + DATA['plug']['length_extra']


def _box(centre, ax, sizes):
    """A box centred on centre, its edges along the three unit vectors ax, of the given sizes."""
    from build123d import Box, Location, Plane
    pl = Plane(origin=centre, x_dir=ax[0], z_dir=ax[2])
    s = Box(*sizes)
    # Plane's y is z × x: the box's second size goes along it, which is ±ax[1]; a box is symmetric, so either does
    return Location(pl) * s


def plug_solid(h):
    """The IDC plug: its body in the header, with the polarising key, and the cover over the crimped ribbon; with
    h.relief (an end the ribbon is folded back from), the strain relief clipped over the fold, a bar with a leg down
    each end. h.t is the ribbon's thickness, set by the route that crimps it."""
    P = DATA['plug']
    st = _stack(h, h.t)
    length = _plug_box(h)
    ax = (h.along, h.even, h.out)

    def layer(lo, hi, size=None):
        return _box(add(h.centre, mul(h.out, (lo + hi) / 2)), ax, (size or length, P['width'], hi - lo))
    s = layer(P['floor'], st['body']) + layer(st['cover'] - P['cover'], st['cover'])
    kl, kd, kh = P['key']
    kc = add(add(h.centre, mul(h.out, P['floor'] + kh / 2)), mul(h.even, P['width'] / 2 + kd / 2))
    s = s + _box(kc, ax, (kl, kd, kh))
    if getattr(h, 'relief', False):
        s = s + layer(st['relief'] - P['relief'], st['relief'])
        leg = P['relief_leg']
        for e in (-1, 1):
            lc = add(h.centre, mul(h.along, e * (length / 2 - leg / 2)))
            lo, hi = st['body'], st['relief'] - P['relief']
            s = s + _box(add(lc, mul(h.out, (lo + hi) / 2)), ax, (leg, P['width'], hi - lo))
    return s


# ---------------------------------------------------------------------------------------------------------------------
# a ribbon's route

class Run:
    def __init__(self, w, offs):
        self.w, self.offs, self.pts, self.rads = w, offs, [], []

    def put(self, p, r=None):
        if self.pts and norm(sub(p, self.pts[-1])) < 1e-6:
            if r is not None:
                self.rads[-1] = r
            return
        self.pts.append(tuple(round(v, 6) for v in p))
        self.rads.append(r)

    def heading(self):
        if len(self.pts) > 1:
            return unit(sub(self.pts[-1], self.pts[-2]))
        return getattr(self, 'start', None)          # a run after a fold starts out the way the fold turned it

    def go(self, p, r=None):
        """To p: straight on along the way it's going as far as p is, then to p, a corner between."""
        d = self.heading()
        cur = self.pts[-1]
        if d is not None:
            v = sub(p, cur)
            k = dot(v, d)
            mid = add(cur, mul(d, k))
            if k > 1e-6 and norm(sub(p, mid)) > 1e-6 and norm(sub(mid, cur)) > 1e-6:
                self.put(mid, r)
            elif k <= 1e-6 and norm(sub(p, mid)) > 1e-6:
                # behind or level: across first, along the axis it has furthest to go that isn't the heading's
                axes = [i for i in range(3) if abs(d[i]) < 0.5]
                i = max(axes, key=lambda i: abs(v[i]))
                step = [0, 0, 0]
                step[i] = v[i]
                if abs(v[i]) > 1e-6 and norm(sub(p, add(cur, tuple(step)))) > 1e-6:
                    self.put(add(cur, tuple(step)), r)
        self.put(p, r)


class Route:
    """A ribbon's path in its build's frame: runs of points joined by folds; its plugs."""

    def __init__(self, c):
        self.c = c
        self.k = DATA['kinds'][c['kind']]
        self.sc = scene_of(c)
        m = c['model']
        self.R = m.get('bend', 1.5)
        t = self.k['thickness']
        self.t, self.p, self.N = t, self.k['pitch'], c['ways']
        self.W = self.N * self.p
        self.runs, self.folds, self.headers, self.notes = [], [], [], []
        steps = m['path']
        plugs = [i for i, s in enumerate(steps) if 'plug' in s]
        for i, s in enumerate(steps):
            if 'plug' in s:
                self._plug(s, i == plugs[0], i == plugs[-1])
            elif 'to' in s:
                cur = self.runs[-1].pts[-1]
                p = list(cur)
                for axis, v in s['to'].items():
                    p['xyz'.index(axis)] = -v if axis == 'y' else v
                self.runs[-1].go(tuple(p), self.R)
            elif 'fold' in s:
                self._fold(s, next(steps[j] for j in range(i + 1, len(steps)) if 'plug' in steps[j]))
            else:
                raise SystemExit(f"{c['id']}: a step is plug, to or fold, not {s}")

    # the ends -------------------------------------------------------------------------------------------------------

    def _side(self, h, s, layer, z_run, through=False):
        """The points from where the ribbon is crimped in a plug outwards, the way s says (the module's docstring
        says what each mode does). At an end, the ribbon is cut flush at the near side, crimped between the plug's
        body and its cover (_stack), out of the far side and folded back round the cover's edge, over it and under
        the strain relief, then on; flat leaves it straight out of the crimp, cut at the far side. At a plug crimped
        through (through), layer 0 is the ribbon on through the crimp and out of the near side, and layer 1 the one
        folded back over the cover; the fold joins them."""
        L = DIRS[s['leave']]
        if abs(dot(L, h.along)) > 1e-6:
            raise SystemExit(f"{self.c['id']}: {h.label} can't be left towards the {s['leave']}: that is along its pins")
        t = self.t
        st = _stack(h, t)
        u0 = dot(h.centre, L)
        pw = DATA['plug']['width']

        def at(off):
            return add(h.centre, mul(h.out, off))

        def pt(u, z=None, off=None):
            p = add(at(st['c'] if off is None else off), mul(L, u - u0))
            return p if z is None else (p[0], p[1], z)
        mode = s.get('mode', 'under')
        if mode == 'flat':
            return [(pt(u0 - pw / 2), None), (pt(u0 + pw / 2), self.R)]
        z_c, z_f = at(st['c'])[2], at(st['f'])[2]
        shroud = max(dot(b, L) for b in h.body)
        u_down = max(shroud, u0 + pw / 2) + t / 2 + CLEAR
        top_face = h.q.z_top + self.sc.std['standoff'] + self.sc.std['sheet']
        edge = max(dot(p, L) for p in h.outline)
        r = (z_f - z_c) / 2                                # the fold round the cover's far edge
        u_fold = u0 - pw / 2 - CLEAR - r
        fold = [(pt(u_fold, z_c), r), (pt(u_fold, z_f), r)]
        cut = (pt(u0 + pw / 2, z_c), None)                # cut flush at the plug's near side
        D, gap = self.k['drape'], self.k['apart']
        rs = t / 2 + CLEAR + 0.05                          # a small step's bends
        # the bend at the plate, turning along it: as wide as the drape where the board above leaves room
        Rb = max(self.R, min(D, h.q.z_top - h.q.thickness - z_run - t - 2 * CLEAR))
        if mode == 'under':
            if not through:
                return [cut] + fold + [(pt(edge + D, z_f), D), (pt(edge + D, z_run), Rb)]
            if layer == 0:                                 # on through the crimp, under the top, inside the fold's
                Ri = D - t - gap
                z_ui = z_c - 2 * rs - 0.02
                return [fold[0], (pt(u_down, z_c), rs), (pt(u_down, z_ui), rs),
                        (pt(edge + Ri, z_ui), Ri), (pt(edge + Ri, z_run), max(self.R, min(Ri, Rb)))]
            return [fold[1], (pt(edge + D, z_f), D), (pt(edge + D, z_run), Rb)]
        if mode == 'drop':
            axis = 0 if abs(L[0]) > 0.5 else 1
            past = s['past'] * L[axis] * (-1 if axis == 1 else 1)
            u = past + t / 2 + CLEAR
            return [cut] + fold + [(pt(u, z_f), self.R), (pt(u, z_run), self.R)]
        if mode == 'over':
            z_over = max(top_face + t / 2 + CLEAR, z_f + 2 * rs + 0.02)
            out = [cut] + fold + [(pt(u_down, z_f), rs), (pt(u_down, z_over), rs)]
            if 'past' in s:                           # on over the top and down beyond a line, as drop does
                axis = 0 if abs(L[0]) > 0.5 else 1
                u = s['past'] * L[axis] * (-1 if axis == 1 else 1) + t / 2 + CLEAR
                out += [(pt(u, z_over), self.R), (pt(u, z_run), self.R)]
            return out
        raise SystemExit(f"{self.c['id']}: mode is under, drop, over or flat, not {mode!r}")

    def _check(self, h, run):
        """Does the ribbon's middle line up with the header, and wire 1 with pin 1?"""
        cur = run.pts[-1]
        off = dot(sub(h.centre, cur), run.w)
        if abs(off) > 0.5:
            self.notes.append(f'{h.label}: {off:.2f} mm off the ribbon\'s middle')
        wire1 = run.offs[0] * dot(run.w, h.along)
        h.wire1_on_pin1 = (wire1 > 0) == (h.pin1 > 0)
        if not h.wire1_on_pin1:
            self.notes.append(f'{h.label}: wire 1 reaches pin {h.ways}, not pin 1 (as routed, the ribbon reaches this '
                              f'plug the other way round)')

    def _plug(self, s, first, last):
        h = Header(self.sc, s['plug'])
        h.t = self.t
        h.relief = s.get('mode', 'under') != 'flat'
        self.headers.append(h)
        if first:
            offs = [h.pin1 * ((self.N - 1) / 2 - i) * self.p for i in range(self.N)]
            run = Run(h.along, offs)
            self.runs.append(run)
            base = self.sc.z_table if s.get('run') == 'table' else self.sc.a['plate']['layers'] * self.sc.std['sheet']
            z_run = base + s.get('lift', 0) + self.t / 2 + CLEAR
            for p, r in self._side(h, s, 0, z_run):
                run.put(p, r)
            h.wire1_on_pin1 = True
            return
        run = self.runs[-1]
        z_run = run.pts[-1][2]
        if last:
            for p, r in self._side(h, s, 0, z_run)[::-1]:
                run.go(p, r)
            self._check(h, run)
            return
        # a plug crimped through: in by one layer, back out by the other; the layer that goes on under the plug's own
        # board is the inner one
        L = DIRS[s['leave']]
        edge = max(dot(p, L) for p in h.outline)
        inner, outer = self._side(h, s, 0, z_run, True), self._side(h, s, 1, z_run, True)
        coming_from_outside = dot(run.pts[-1], L) > edge
        first_, then = (outer, inner) if coming_from_outside else (inner, outer)
        for p, r in first_[::-1]:
            run.go(p, r)
        self._check(h, run)
        for p, r in then:
            run.go(p, r)

    # a fold ---------------------------------------------------------------------------------------------------------

    def _fold(self, s, nxt):
        run = self.runs[-1]
        dA, wA = run.heading(), run.w
        dB = DIRS[s['fold']]
        if abs(abs(dot(dB, wA)) - 1) > 1e-6:
            raise SystemExit(f"{self.c['id']}: a fold turns the ribbon across itself; {s['fold']} isn't across it")
        n = unit(cross(dA, wA))
        lift = DIRS[s.get('lift', 'up')]
        if dot(n, lift) < 0:
            n = mul(n, -1)
        cur = run.pts[-1]
        if 'at' in s:
            axis, v = next(iter(s['at'].items()))
            p = list(cur)
            p['xyz'.index(axis)] = -v if axis == 'y' else v
            run.go(tuple(p), self.R)
            dA = run.heading()
            n = unit(cross(dA, wA))
            if dot(n, lift) < 0:
                n = mul(n, -1)
            cur, k = run.pts[-1], 0
        else:
            h = Header(self.sc, nxt['plug'])
            k = dot(sub(h.centre, cur), dA) - self.W / 2
        F = add(cur, mul(dA, k))
        run.go(F, self.R)
        gap = self.t + 0.02
        cA = dot(wA, dB)
        self.folds.append(dict(F=F, dA=dA, wA=wA, dB=dB, n=n, offs=list(run.offs), cA=cA, gap=gap))
        offs = [o * cA for o in run.offs]
        nr = Run(dA, offs)
        nr.put(add(add(add(F, mul(dA, self.W / 2)), mul(dB, self.W / 2)), mul(n, gap)))
        nr.start = dB
        self.runs.append(nr)

    def length(self):
        total = sum(_path_length(r.pts, r.rads) for r in self.runs)
        return total + self.W * len(self.folds)


# ---------------------------------------------------------------------------------------------------------------------
# solids along a path: straight pieces and bends, each a profile moved or turned

def _corners(pts, rads):
    """[(kind, data)]: 'line' (a, b) and 'arc' (start, centre, axis, degrees) along a polyline with its corners rounded."""
    out, prev = [], pts[0]
    for k in range(1, len(pts) - 1):
        r = rads[k] or 0
        d0, d1 = unit(sub(pts[k], pts[k - 1])), unit(sub(pts[k + 1], pts[k]))
        c = max(-1, min(1, dot(d0, d1)))
        th = math.acos(c)
        if th < 1e-6 or r == 0:
            continue
        T = r * math.tan(th / 2)
        a, b = sub(pts[k], mul(d0, T)), add(pts[k], mul(d1, T))
        if norm(sub(a, prev)) < -1e-6 or dot(sub(a, prev), d0) < -1e-4:
            raise SystemExit(f'a bend of {r} at {pts[k]} doesn\'t fit: the straight before it is too short')
        centre = add(pts[k], mul(unit(sub(d1, d0)), r / math.cos(th / 2)))
        out.append(('line', (prev, a)))
        out.append(('arc', (a, centre, unit(cross(d0, d1)), math.degrees(th), d0)))
        prev = b
    if dot(sub(pts[-1], prev), unit(sub(pts[-1], pts[-2]))) < -1e-4:
        raise SystemExit(f'a bend before {pts[-1]} doesn\'t fit: the last straight is too short')
    out.append(('line', (prev, pts[-1])))
    return [o for o in out if o[0] == 'arc' or norm(sub(o[1][1], o[1][0])) > 1e-6]


def _path_length(pts, rads):
    total = 0
    for kind, d in _corners(pts, rads):
        total += norm(sub(d[1], d[0])) if kind == 'line' else norm(sub(d[0], d[1])) * math.radians(d[3])
    return total


def _profile(origin, x_dir, z_dir, shape):
    from build123d import BuildSketch, Circle, Ellipse, Plane, Rectangle, SlotOverall
    with BuildSketch(Plane(origin=origin, x_dir=x_dir, z_dir=z_dir)) as sk:
        kind, a, b = shape
        if kind == 'slot':
            SlotOverall(a, b)
        elif kind == 'rect':
            Rectangle(a, b)
        elif kind == 'ellipse':
            Ellipse(a / 2, b / 2)
        else:
            Circle(a / 2)
    return sk.sketch.faces()[0]


def _along(pts, rads, w, shape):
    """One strip (shape across w) or round cable (w any way across) along a path, as one solid: a straight piece for each
    straight, a turned one for each bend, fused."""
    from build123d import Axis, Compound, extrude, revolve
    parts = []
    for kind, d in _corners(pts, rads):
        if kind == 'line':
            a, b = d
            dd = unit(sub(b, a))
            x = w if abs(dot(w, dd)) < 1e-6 else unit(cross(dd, (0, 0, 1) if abs(dd[2]) < 0.9 else (1, 0, 0)))
            parts.append(extrude(_profile(a, x, dd, shape), amount=norm(sub(b, a))))
        else:
            a, centre, ax, deg, d0 = d
            x = w if abs(dot(w, d0)) < 1e-6 else unit(cross(d0, ax))
            parts.append(revolve(_profile(a, x, d0, shape), axis=Axis(centre, ax), revolution_arc=deg))
    if len(parts) == 1:
        return parts[0]
    try:                                          # one solid: no end caps between the pieces, a third the faces
        return parts[0].fuse(*parts[1:]).clean()
    except Exception:
        return Compound(children=parts)


# ---------------------------------------------------------------------------------------------------------------------
# a ribbon's model

def _trsf_move(v):
    import stepfile
    return stepfile.move(*v)


def _trsf_axes(origin, x, y, z):
    from OCP.gp import gp_Trsf
    t = gp_Trsf()
    t.SetValues(x[0], y[0], z[0], origin[0], x[1], y[1], z[1], origin[1], x[2], y[2], z[2], origin[2])
    return t


def ribbon_parts(rt):
    """[(label, shape, colour, placements)] of a ribbon: each run's wire once a colour, placed for each wire of that
    colour; at each fold, each wire's two straight pieces up to and from the crease, one product a colour; the plugs."""
    c, k = rt.c, rt.k
    scheme = DATA['schemes'][c['colours']]
    col = COLOURS
    out = []
    for ri, run in enumerate(rt.runs):
        if len(run.pts) < 2:
            continue
        one = _along(run.pts, run.rads, run.w, ('ellipse', rt.p, rt.t))
        for ci, name in enumerate(scheme):
            places = [_trsf_move(mul(run.w, o)) for i, o in enumerate(run.offs) if i % len(scheme) == ci]
            if places:
                out.append((f'run {ri + 1}, {name} wire', one, col[name], places))
    from build123d import Compound, extrude
    for fi, f in enumerate(rt.folds):
        W = rt.W
        by_colour = {}
        for i, o in enumerate(f['offs']):
            ci = o * f['cA']                      # the wire's place across the square, along dB, from its middle
            a = ci + W / 2                        # how far it goes along dA before the crease
            name = scheme[i % len(scheme)]
            # under: from the near edge along dA, at ci across; over: from the crease along dB, lifted
            for start, d, x, length in (
                    (add(f['F'], mul(f['wA'], o)), f['dA'], f['wA'], a),
                    (add(add(add(f['F'], mul(f['dA'], a)), mul(f['dB'], ci)), mul(f['n'], f['gap'])), f['dB'], f['dA'], W / 2 - ci)):
                if length > 1e-6:
                    by_colour.setdefault(name, []).append(extrude(_profile(start, x, d, ('ellipse', rt.p, rt.t)), amount=length))
        for name, pieces in by_colour.items():
            out.append((f'fold {fi + 1}, {name} wires', Compound(children=pieces), col[name], None))
    for h in rt.headers:
        out.append((f'plug in {h.label}', plug_solid(h), col['plug'], None))
    return out


def ribbon_strip(rt):
    """The ribbon as one strip its full width, and its plugs, for the fit."""
    from build123d import Box, Location
    out = []
    for run in rt.runs:
        if len(run.pts) > 1:
            out.append(('the ribbon', _along(run.pts, run.rads, run.w, ('rect', rt.W, rt.t))))
    for f in rt.folds:
        W = rt.W
        sq = add(f['F'], mul(f['dA'], W / 2))
        z = unit(cross(f['dA'], f['wA']))           # a placement must turn, never mirror
        for lift in (0, f['gap']):
            out.append(('the ribbon, folded', Location(_trsf_axes(add(sq, mul(f['n'], lift)), f['dA'], f['wA'], z)) * Box(W, W, rt.t)))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# a flat flexible cable: the pilot's route, in the board's frame, moved into the build's

def _model_offset(pcb, ref, model):
    import re
    t = open(pcb).read()
    i = t.find(f'(property "Reference" "{ref}"')
    s, e = t.rfind('\n\t(footprint ', 0, i), t.find('\n\t(footprint ', i)
    m = re.search(re.escape(model) + r'"\s*\(offset\s*\(xyz ([-\d.e]+) ([-\d.e]+) ([-\d.e]+)\)', t[s:e if e > 0 else None])
    if not m:
        raise SystemExit(f'{pcb}: {ref} has no model {model}')
    return tuple(float(v) for v in m.groups())


def _turn(deg, p):
    th = math.radians(deg)
    return (math.cos(th) * p[0] - math.sin(th) * p[1], math.sin(th) * p[0] + math.cos(th) * p[1])


def _socket(c, q, at, solids):
    """A flat cable socket in the board's STEP frame (x, -y, z up from its top face): its face, the way out, its
    depth, the height of its base, and its socket and lever as solids (when solids)."""
    m = c['model']
    if 'module' in at:
        part = q.parts[at['module']]
        name = next(os.path.basename(x)[:-5] for x in part['models'] if 'Module' in x)
        d = json.load(open(os.path.join(repos.repo_dir(q.repo), 'Models', f'{name}.json')))
        pcb = os.path.join(repos.repo_dir(q.repo), 'Hardware', q.name, f'Rev {q.rev}', f'{q.name}.kicad_pcb')
        seat = _model_offset(pcb, at['module'], f'{name}.step')[2]
        top = d['board']['z'] + d['board']['thickness']
        sock = next(p for p in d['parts'] if p['what'] == 'flat cable socket')
        lever = next(p for p in d['parts'] if p['what'] == "flat cable socket's lever")
        boxes = [(*s['box'][:2], top + s['z'][0], *s['box'][2:], top + s['z'][1]) for s in (sock, lever)]
        place = dict(x=part['x'], y=part['y'], z=seat, angle=part['rot'])
        what = f"{at['module']}'s flat cable socket"
    else:
        import adapters
        e = next(e for e in adapters._entries(q.repo) if e['board'] == q.name and q.rev in e['revs'])
        pose = adapters._pose(q.repo, e, q.rev, e['default'] if at['adapter'] == 'default' else at['adapter'])[0]
        d = adapters.model_data(q.repo, pose.model)
        sock = next(p for p in d['parts'] if p['what'] == "the flat cable's socket")
        lever = next(p for p in d['parts'] if p['what'] == "the flat cable socket's lever")
        boxes = [tuple(s['box']) for s in (sock, lever)]
        place = dict(x=pose.x, y=pose.y, z=pose.z, angle=pose.angle)
        what = f"the {pose.adapter} adapter's flat cable socket"
    (sx0, sy0, sz0, sx1, sy1, _), (lx0, ly0, _, lx1, ly1, _) = boxes
    sc_, lc = ((sx0 + sx1) / 2, (sy0 + sy1) / 2), ((lx0 + lx1) / 2, (ly0 + ly1) / 2)
    out = unit((lc[0] - sc_[0], lc[1] - sc_[1], 0))[:2]
    out = (round(out[0]), round(out[1]))
    xs, ys = (min(sx0, lx0), max(sx1, lx1)), (min(sy0, ly0), max(sy1, ly1))
    if out[1]:
        face, depth = (sc_[0], ys[1] if out[1] > 0 else ys[0]), ys[1] - ys[0]
    else:
        face, depth = (xs[1] if out[0] > 0 else xs[0], sc_[1]), xs[1] - xs[0]
    fx, fy = _turn(place['angle'], face)
    r = dict(what=what, face=(place['x'] + fx, -place['y'] + fy), out=_turn(place['angle'], out), depth=depth,
             base=place['z'] + sz0)
    if solids:
        from build123d import Box, Pos, Rot
        r['solids'] = [Pos(place['x'], -place['y'], place['z']) * Rot(0, 0, place['angle']) *
                       (Pos((b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2) * Box(b[3] - b[0], b[4] - b[1], b[5] - b[2]))
                       for b in boxes]
    return r


class FFC:
    def __init__(self, c):
        self.c = c
        self.k = DATA['kinds'][c['kind']]
        self.sc = scene_of(c)
        m = c['model']
        self.q = self.sc.board(m['board'])
        A, B = _socket(c, self.q, m['a'], False), _socket(c, self.q, m['b'], False)
        o = A['out']
        if (round(B['out'][0] + o[0], 6), round(B['out'][1] + o[1], 6)) != (0, 0):
            raise SystemExit(f"{c['id']}: its two sockets don't face each other")
        w = (-o[1], o[0])
        cross_ = [s['face'][0] * w[0] + s['face'][1] * w[1] for s in (A, B)]
        mid = sum(cross_) / 2
        u = [s['face'][0] * o[0] + s['face'][1] * o[1] for s in (A, B)]
        za, zb = A['base'] + m['slot'], B['base'] + m['slot']
        self.insert = [s['depth'] - 0.3 for s in (A, B)]
        pt = lambda uu, z: (o[0] * uu + w[0] * mid, o[1] * uu + w[1] * mid, z)
        v1 = u[1] - m['arrive'] - m['drop']
        if v1 - u[0] < self.k['stiffener']['out'] + m['bend']:
            raise SystemExit(f"{c['id']}: the sockets are too close for the drop and the stiffener")
        board_pts = [pt(u[0] - self.insert[0], za), pt(v1, za), pt(u[1] - m['arrive'], zb), pt(u[1] + self.insert[1], zb)]
        # into the build's frame: the board's STEP frame (x, -y, z) is its PCB frame (x, y) with y flipped
        self.pts = [self.q.to(x, -y, z) for x, y, z in board_pts]
        self.w = unit(self.q.vec(w[0], -w[1], 0))
        self.rads = [None] + [m['bend']] * (len(self.pts) - 2) + [None]
        self.apart = abs(cross_[0] - cross_[1])

    def length(self):
        return _path_length(self.pts, self.rads)

    def parts(self):
        from build123d import Box, Location
        k, n = self.k, self.c['ways']
        width, t = (n + 1) * k['pitch'], k['thickness']
        col = COLOURS
        out = [('flat cable', _along(self.pts, self.rads, self.w, ('rect', width, t)), col[DATA['schemes'][self.c['colours']][0]], None)]
        st = k['stiffener']
        for (p0, p1), ins in ((self.pts[:2], self.insert[0]), (self.pts[:-3:-1], self.insert[1])):
            d = unit(sub(p1, p0))
            length = ins + st['out']
            nrm = unit(cross(d, self.w))
            nrm = nrm if nrm[2] >= 0 else mul(nrm, -1)
            centre = add(add(p0, mul(d, length / 2)), mul(nrm, t / 2 + st['thickness'] / 2))
            out.append(('stiffener', Location(_trsf_axes(centre, self.w, unit(cross(nrm, self.w)), nrm)) *
                        Box(width, length, st['thickness']), col['stiffener'], None))
        return out

    def sockets(self):
        out = []
        for at in (self.c['model']['a'], self.c['model']['b']):
            sk = _socket(self.c, self.q, at, True)
            sk['solids'] = [self.q.place(s) for s in sk['solids']]
            out.append(sk)
        return out

    def board_extras(self):
        """The module, the adapter and its holder, in the build's frame, for the fit."""
        import adapters, modules
        from build123d import Pos, Rot
        q, m = self.q, self.c['model']
        e = next(e for e in adapters._entries(q.repo) if e['board'] == q.name and q.rev in e['revs'])
        pose, brd, hold, ad, x = adapters.scene(q.repo, e, q.rev, e['default'])
        out = [(f'the {pose.holder}', q.place(hold))]
        for colour, label, s in adapters._solids(x['model']):
            if 'flat cable' not in label:
                out.append((f'the {pose.adapter} adapter: {label}', q.place(Pos(pose.x, -pose.y, pose.z) * Rot(0, 0, pose.angle) * s)))
        mod = m['a']['module']
        part = q.parts[mod]
        name = next(os.path.basename(x)[:-5] for x in part['models'] if 'Module' in x)
        d = json.load(open(os.path.join(repos.repo_dir(q.repo), 'Models', f'{name}.json')))
        pcb = os.path.join(repos.repo_dir(q.repo), 'Hardware', q.name, f'Rev {q.rev}', f'{q.name}.kicad_pcb')
        seat = _model_offset(pcb, mod, f'{name}.step')[2]
        for colour, label, s in modules._solids(d):
            if 'flat cable' not in label:
                out.append((f'{mod}, the module: {label}', q.place(Pos(part['x'], -part['y'], seat) * Rot(0, 0, part['rot']) * s)))
        sock = q.bands(dict(part, height=min(part['height'], seat)))
        if sock is not None:
            out.append((f"{q.label} {mod}'s socket", sock))
        return out

    def strip(self):
        return [(l, s) for l, s, _, _ in self.parts()]


# ---------------------------------------------------------------------------------------------------------------------
# a round cable with a DB-25 hood at each end

class Round:
    def __init__(self, c):
        self.c, self.sc = c, scene_of(c)
        m = c['model']
        self.k = DATA['kinds'][c['kind']]
        H = self.k['hood']
        self.ends = []
        for end in (m['a'], m['b']):
            q = self.sc.board(end['board'])
            p = q.parts[end['ref']]
            x0, y0, x1, y1 = p['pads']
            bx0, by0, bx1, by1 = p['body']
            pc, bc = ((x0 + x1) / 2, (y0 + y1) / 2), ((bx0 + bx1) / 2, (by0 + by1) / 2)
            dx, dy = bc[0] - pc[0], bc[1] - pc[1]
            face = (1 if dx > 0 else -1, 0) if abs(dx) > abs(dy) else (0, 1 if dy > 0 else -1)
            extent = (bx1 if face[0] > 0 else bx0, bc[1]) if face[0] else (bc[0], by1 if face[1] > 0 else by0)
            f3 = unit(q.vec(face[0], face[1], 0))
            # the hood's face meets the connector's flange, the shell's length back from its tip
            mouth = q.to(extent[0], extent[1], p['height'] / 2)
            mouth = add(mouth, mul(f3, -H['shell']))
            edge = max(dot(o, f3) for o in q.outline()) + getattr(q, 'wall', 0)
            if dot(mouth, f3) < edge:
                mouth = add(mouth, mul(f3, edge - dot(mouth, f3)))
            long = unit(q.vec(1, 0, 0) if face[1] else q.vec(0, 1, 0))
            # the hood as wide as the connector's flange and as tall as the connector, from its measured data
            width = (bx1 - bx0) if face[1] else (by1 - by0)
            self.ends.append(dict(q=q, ref=end['ref'], face=f3, mouth=mouth, long=long, out=unit(q.vec(0, 0, 1)),
                                  width=width, height=p['height']))
        self.own = {f"the hood on {e['q'].label} {e['ref']}": f"{e['q'].label} {e['ref']}" for e in self.ends}
        z_table = self.sc.z_table
        r = self.k['diameter'] / 2
        pts = []
        a, b = self.ends
        depth = H['straight'] + H['taper']
        pts.append(add(a['mouth'], mul(a['face'], depth)))
        pts.append(add(a['mouth'], mul(a['face'], depth + m['lead'])))
        for x, y, z in m['via']:
            pts.append((x, -y, z_table + r + CLEAR if z == 'table' else z))
        pts.append(add(b['mouth'], mul(b['face'], depth + m['lead'])))
        pts.append(add(b['mouth'], mul(b['face'], depth)))
        self.pts = pts
        self.rads = [None] + [m['bend']] * (len(pts) - 2) + [None]

    def length(self):
        return _path_length(self.pts, self.rads)

    def hoods(self):
        """Each end's moulded hood: the connector's own width and height, its edges rounded, for the kind's straight,
        then tapering over its taper into a boot round the cable."""
        from build123d import BuildSketch, Plane, RectangleRounded, extrude, loft
        H = self.k['hood']
        out = []
        for e in self.ends:
            def section(at, w, h):
                pl = Plane(origin=add(e['mouth'], mul(e['face'], at)), x_dir=e['long'], z_dir=e['face'])
                with BuildSketch(pl) as sk:
                    RectangleRounded(w, h, min(H['round'], w / 2 - 0.01, h / 2 - 0.01))
                return sk.sketch
            body = section(0, e['width'], e['height'])
            bw, bh = H['boot']
            s = extrude(body, amount=H['straight']) + \
                loft([section(H['straight'], e['width'], e['height']), section(H['straight'] + H['taper'], bw, bh)])
            out.append((f"the hood on {e['q'].label} {e['ref']}", s))
        return out

    def parts(self):
        col = COLOURS
        cab = _along(self.pts, self.rads, (0, 0, 1), ('circle', self.k['diameter'], 0))
        return [('cable', cab, col['cable'], None)] + [(l, s, col['hood'], None) for l, s in self.hoods()]

    def strip(self):
        return [(l, s) for l, s, _, _ in self.parts()]


# ---------------------------------------------------------------------------------------------------------------------
# a cable, whatever its kind

def route(c):
    r = c['model']['route']
    return Route(c) if r == 'ribbon' else FFC(c) if r == 'ffc' else Round(c) if r == 'round' else None


def model_parts(c):
    rt = route(c)
    return ribbon_parts(rt) if isinstance(rt, Route) else rt.parts()


def file_name(c):
    return f"{c['id']}.stpZ"


def make(c, folder):
    """The cable's model, gzipped STEP, in its build's frame: (path, bytes)."""
    import stepfile
    path = os.path.join(folder, file_name(c))
    return path, stepfile.write(path, c['id'], model_parts(c))


def _vol(a, b):
    try:
        v = a & b
    except Exception:
        return 0.0
    return 0.0 if v is None else sum(s.volume for s in v.solids())


def fit(c, others=()):
    """{what: overlap mm³} of the cable with everything of its build near it, and with the build's other cables."""
    from build123d import Compound
    rt = route(c)
    sc = rt.sc
    skip = set()
    if isinstance(rt, FFC):
        mod = rt.c['model']['a']['module']
        skip = {(rt.q.label, mod)}
    if isinstance(rt, Route):
        mine = ribbon_strip(rt)
        plugs = [(f'the plug in {h.label}', plug_solid(h), (h.q.label, h.part['ref'])) for h in rt.headers]
        skip = {p[2] for p in plugs}
    else:
        mine, plugs = rt.strip(), []
    near = Compound(children=[s for _, s in mine] + [p for _, p, _ in plugs]).bounding_box()
    things = sc.solids(near, skip)
    if isinstance(rt, FFC):
        things += rt.board_extras()
    hood_on = getattr(rt, 'own', {})
    for oc in others:
        things += [(f"the {oc['id']}", s) for _, s in (route(oc).strip() if not isinstance(route(oc), Route) else ribbon_strip(route(oc)))]
    out = {}
    for label, s in things:
        for ml, ms in mine:
            if hood_on.get(ml) == label:               # a hood over its own connector's shell: that's how it mates
                continue
            v = _vol(ms, s)
            if v > TOUCH:
                out[f'{ml} and {label}'] = out.get(f'{ml} and {label}', 0) + v
        for pl, ps, own in plugs:
            if label == f'{own[0]} {own[1]}':
                continue
            v = _vol(ps, s)
            if v > TOUCH:
                out[f'{pl} and {label}'] = v
    if isinstance(rt, FFC):
        for sk in rt.sockets():
            v = sum(_vol(ms, s) for _, ms in mine for s in sk['solids'])
            out[f"in its socket: {sk['what']}"] = v
    return out


def _report(do_fit):
    for c in cables():
        ends = ' to '.join(f"{e.get('board')} {e.get('rev', '')} {e.get('ref') or ''}".replace('  ', ' ').strip() for e in c['ends'])
        print(f"{c['id']}: {c['kind']}, {c['ways']} ways, {c.get('count', 1)} of it; {'page build' if c['page'] else 'other build'}; {ends or 'no cable'}")
        if c.get('model'):
            rt = route(c)
            print(f"  modelled in the {c['model']['build']} build's frame: {rt.length():.1f} mm along its middle")
            for n in getattr(rt, 'notes', []):
                print(f'  NOTE {n}')
            if do_fit:
                others = [o for o in cables() if o is not c and o.get('model') and o['model']['build'] == c['model']['build']
                          and o['repo'] == c['repo']]
                f = fit(c, others)
                for k, v in f.items():
                    print(f'  {v:9.3f} mm³  {k}')
                if not any(not k.startswith('in its socket') for k in f):
                    print('  no overlap')


if __name__ == '__main__':
    repos.use_venv()
    _report('--fit' in sys.argv)
