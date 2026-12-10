"""One build, assembled in its plate's frame: what the cables are fitted against, and what a preview shows. Needs
build123d (repos.use_venv).

  load(repo, plate, build, variant=None)
                             a Scene: the plate's data (the KiCad repository's CAD/Parts/<plate>/<plate>.json), its
                             boards, the boards, breadboards and enclosures scene.json adds, and the table's height;
                             with variant, the build changed for one close-up: cards lifted out of their slots, or
                             boards left out (_varied)
  Scene.board(name, n=1)     the n-th board of that name, a Board
  Scene.solids(near=None)    [(label, solid)]: everything a cable must clear, as simple solids
  Scene.models(folder)       [(STEP file, its placement)]: everything a preview shows, written into folder

The frame is the one tools/hardware.py places its pieces in, with y flipped, so a solid can be built in it directly:
x to the right and y towards the back (the plate's data has y towards the front, so a plate point (x, y) is (x, -y)
here), z up from the plate's underside. The table, where the plate's rubber feet stand, is below 0.

A Board maps its PCB file's frame (x, y as KiCad draws them, z up from the board's top face) into this one. A board on
the plate is placed as the plate's data places it (Tools/cad/assembly.py). A board the plate's data doesn't place is
scene.json's: on a breadboard by two of its pins, standing in a card slot (a cart in its shell too), or lying on the
table in its enclosure.
Measured boards (CAD/Boards/ in their repository) bring their parts' measured shapes; a board that isn't measured (the
GPIO Card, the Breadboard Helper) is read from its PCB file, its board and its box headers only.
"""
import collections, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repos
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, 'scene.json')))
# a box header's body round its pads, and its shroud's height above the board, by its pins: the 40-way bus header
# (Models/6502 Bus Connector.step) and the 12-way GPIO header, as their measured parts on the boards have them
HEADERS = {40: (3.315, 5.1, 8.85), 12: (3.175, 5.08, 8.14)}


# ---------------------------------------------------------------------------------------------------------------------
# a board, wherever it is

def _affine(f):
    """(R, T) of an affine map f(x, y, zb) -> (X, Y, Z), found by evaluating it."""
    o = f(0, 0, 0)
    cols = [tuple(a - b for a, b in zip(f(*e), o)) for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
    return [[cols[j][i] for j in range(3)] for i in range(3)], o


class Board:
    """A board in the scene: to(x, y, zb) takes a point in its PCB file's frame (zb up from its top face) into the
    scene's; data is its measured data, or what its PCB file gives; parts by reference."""

    def __init__(self, repo, name, rev, data, to, z_top=None, label=None):
        self.repo, self.name, self.rev, self.data, self.to = repo, name, rev, data, to
        self.thickness = data['thickness']
        self.z_top = z_top
        self.label = label or name
        self.R, self.T = _affine(to)
        self.parts = {p['ref']: p for p in data['parts']}

    def vec(self, dx, dy, dz):
        return tuple(sum(self.R[i][j] * v for j, v in enumerate((dx, dy, dz))) for i in range(3))

    def step(self):
        return os.path.join(repos.repo_dir(self.repo), 'CAD', 'Models', self.name, f'Rev {self.rev}', f'{self.name}.step')

    def trsf(self):
        """The placement of KiCad's STEP of the board: its frame is (x, -y, z up from the board's underside)."""
        from OCP.gp import gp_Trsf
        th = self.thickness
        R, T = _affine(lambda X, Y, Z: self.to(X, -Y, Z - th))
        t = gp_Trsf()
        t.SetValues(R[0][0], R[0][1], R[0][2], T[0], R[1][0], R[1][1], R[1][2], T[1], R[2][0], R[2][1], R[2][2], T[2])
        return t

    def flat_turn(self):
        """(dx, dy, dz, degrees counterclockwise) when the board lies flat face up, for KiCad's model offset; else None."""
        th = self.thickness
        R, T = _affine(lambda X, Y, Z: self.to(X, -Y, Z - th))
        if abs(R[2][2] - 1) > 1e-9:
            return None
        return T[0], T[1], T[2], math.degrees(math.atan2(R[1][0], R[0][0]))

    def outline(self):
        """The board's outline in the scene, as (x, y) points: it lies in a plane, flat or upright."""
        return [self.to(x, y, 0) for x, y in self.data['outlines'][0]]

    def solid(self):
        """The board as a slab, its holes left in."""
        from build123d import BuildSketch, Polygon, Pos, extrude, Location, Cylinder
        with BuildSketch() as sk:
            Polygon(*[(x, -y) for x, y in self.data['outlines'][0]], align=None)
        s = Pos(0, 0, -self.thickness) * extrude(sk.sketch, amount=self.thickness)
        for h in self.data['holes']:
            s = s - Pos(h['x'], -h['y'], -self.thickness / 2) * Cylinder(h['drill'] / 2, self.thickness + 0.2)
        return self.place(s)

    def place(self, s):
        """A solid drawn in the board's STEP frame with z 0 its top face (x, -y, zb), moved into the scene."""
        from build123d import Location
        from OCP.gp import gp_Trsf
        R, T = _affine(lambda X, Y, Z: self.to(X, -Y, Z))
        t = gp_Trsf()
        t.SetValues(R[0][0], R[0][1], R[0][2], T[0], R[1][0], R[1][1], R[1][2], T[1], R[2][0], R[2][1], R[2][2], T[2])
        return Location(t) * s

    def bands(self, part, near=None):
        """A part's measured profile, its 1 mm bands as boxes in the board's frame, moved into the scene; a header
        read from a PCB file is its body's box. None for a part more than 3 mm from near (a bounding box)."""
        from build123d import Box, Pos
        if part.get('body') and near is not None:
            xs, ys, zs = zip(*[self.to(x, y, z) for x in part['body'][0::2] for y in part['body'][1::2] for z in (0, part['height'])])
            if (max(xs) < near.min.X - 3 or min(xs) > near.max.X + 3 or max(ys) < near.min.Y - 3 or min(ys) > near.max.Y + 3
                    or max(zs) < near.min.Z - 3 or min(zs) > near.max.Z + 3):
                return None
        out = None
        for z, (x0, y0, x1, y1) in part['profile']:
            top = min(z + 1, part['height'])
            if top <= z:
                continue
            b = Pos((x0 + x1) / 2, -(y0 + y1) / 2, (z + top) / 2) * Box(abs(x1 - x0), abs(y1 - y0), top - z)
            out = b if out is None else out + b
        return None if out is None else self.place(out)


def _from_pcb(repo, name, rev):
    """A board's data read from its PCB file, as Tools/cad/boards.py would give it measured: its outline, its holes,
    and its box headers (a body round the pads, the shroud's height); other parts aren't read."""
    t = open(os.path.join(repos.repo_dir(repo), 'Hardware', name, f'Rev {rev}', f'{name}.kicad_pcb')).read()
    segs = []
    for m in re.finditer(r'\(gr_(line|arc)\s*\(start ([-\d.]+) ([-\d.]+)\)(?:\s*\(mid ([-\d.]+) ([-\d.]+)\))?\s*'
                         r'\(end ([-\d.]+) ([-\d.]+)\)(?:(?!\(gr_).)*?\(layer "Edge\.Cuts"\)', t, re.S):
        v = [float(x) if x else None for x in m.groups()[1:]]
        pts = [(v[0], v[1])] + ([(v[2], v[3])] if v[2] is not None else []) + [(v[4], v[5])]
        if m.group(1) == 'arc':                       # a few points along it
            (ax, ay), (mx, my), (bx, by) = pts
            d = 2 * (ax * (my - by) + mx * (by - ay) + bx * (ay - my))
            ux = ((ax * ax + ay * ay) * (my - by) + (mx * mx + my * my) * (by - ay) + (bx * bx + by * by) * (ay - my)) / d
            uy = ((ax * ax + ay * ay) * (bx - mx) + (mx * mx + my * my) * (ax - bx) + (bx * bx + by * by) * (mx - ax)) / d
            r = math.hypot(ax - ux, ay - uy)
            a0, am, a1 = (math.atan2(p[1] - uy, p[0] - ux) for p in pts)
            span = (a1 - a0) % (2 * math.pi)
            if not ((am - a0) % (2 * math.pi)) < span:
                span -= 2 * math.pi
            pts = [(ux + r * math.cos(a0 + span * k / 6), uy + r * math.sin(a0 + span * k / 6)) for k in range(7)]
        segs.append(pts)
    loop = list(segs.pop(0))
    while segs:                                       # chain the segments into one outline
        end = loop[-1]
        i, rev_ = next((i, False) for i, s in enumerate(segs) if math.dist(s[0], end) < 1e-3) if any(
            math.dist(s[0], end) < 1e-3 for s in segs) else next((i, True) for i, s in enumerate(segs) if math.dist(s[-1], end) < 1e-3)
        s = segs.pop(i)
        loop += (s[::-1] if rev_ else s)[1:]
    parts, holes = [], []
    for m in re.finditer(r'\n\t\(footprint "([^"]+)"(.*?)\n\t\)', t, re.S):
        body = m.group(2)
        ref = re.search(r'"Reference" "([^"]*)"', body).group(1)
        a = [float(v) for v in re.search(r'\n\t\t\(at ([-\d. ]+)\)', body).group(1).split()]
        th = math.radians(a[2] if len(a) > 2 else 0)
        pads, every = {}, []
        for p in re.finditer(r'\(pad "([^"]*)" (\w+) \w+\s*\(at ([-\d.]+) ([-\d.]+)', body):
            x, y = float(p.group(3)), float(p.group(4))
            pads[p.group(1)] = (a[0] + x * math.cos(th) + y * math.sin(th), a[1] - x * math.sin(th) + y * math.cos(th))
            every.append(pads[p.group(1)])     # a card edge names its pads by signal, GND and VCC twice each
        side = 'B' if re.search(r'\n\t\t\(layer "B\.', body) else 'F'
        if ref.startswith('H') and 'MountingHole' in m.group(1):
            d = re.search(r'\(drill ([\d.]+)', body)
            holes.append({'ref': ref, 'x': a[0], 'y': a[1], 'drill': float(d.group(1)) if d else 3.2})
            continue
        n = len(pads)
        if side == 'F' and ref.startswith('J') and n in HEADERS and ('Bus Connector' in m.group(1) or 'GPIO Connector' in m.group(1)):
            xs, ys = zip(*pads.values())
            gx, gy, h = HEADERS[n]
            if max(xs) - min(xs) > max(ys) - min(ys):
                gx, gy = gy, gx
            body_ = [min(xs) - gx, min(ys) - gy, max(xs) + gx, max(ys) + gy]
            parts.append({'ref': ref, 'value': re.search(r'"Value" "([^"]*)"', body).group(1), 'side': 'F',
                          'x': pads['1'][0], 'y': pads['1'][1], 'pads': [min(xs), min(ys), max(xs), max(ys)],
                          'body': body_, 'height': h, 'profile': [[0, body_]] + [[z, body_] for z in range(1, math.ceil(h))],
                          'rot': a[2] if len(a) > 2 else 0, 'models': [], 'pins': pads, 'pad_places': every})
        else:
            parts.append({'ref': ref, 'side': side, 'pins': pads, 'pad_places': every, 'profile': [], 'height': 0,
                          'body': None, 'models': []})
    xs, ys = zip(*loop)
    th = float(re.search(r'\(general\s*\(thickness ([\d.]+)', t).group(1))
    return {'outlines': [loop], 'holes': holes, 'parts': parts, 'thickness': th,
            'edge_box': [min(xs), min(ys), max(xs), max(ys)], 'measured': False}


def _board_data(repo, name, rev):
    import boards
    pcb = _from_pcb(repo, name, rev)
    folder = os.path.join(repos.repo_dir(repo), 'CAD', 'Boards', name, f'Rev {rev}')
    if not os.path.exists(os.path.join(folder, 'Parts.json')):
        return pcb
    b = boards.board(repo, name, rev)
    b['parts']                                       # read only when asked for
    d = dict(b, measured=True)
    for p in d['parts']:                             # the pins of every part, which the measured data doesn't keep
        q = next((q for q in pcb['parts'] if q['ref'] == p['ref']), {})
        p['pins'], p['pad_places'] = q.get('pins', {}), q.get('pad_places', [])
    return d


# ---------------------------------------------------------------------------------------------------------------------
# the build

class Scene:
    def __init__(self, repo, plate, build, variant=None):
        import assembly, hardware
        self.repo, self.plate_name, self.build_name = repo, plate, build
        self.spec = DATA['builds'].get(f'{repo}|{build}', {})
        self.variant = variant or {}
        if self.variant:
            self.spec = _varied(self.spec, self.variant, f'{repo}|{build}')
        self.a = assembly.load(repo, f'CAD/Parts/{plate}/{plate}.json')
        # a newer revision of a board, on the same holes, than the plate's data places (scene.json's revs)
        revs = self.spec.get('revs', {})
        if revs:
            for b in self.a['builds']:
                for e in b['boards'] if b['name'] == build else []:
                    if e['board'] in revs:
                        e['rev'] = revs[e['board']]
            assembly.arrange(repo, self.a)
        self.b = next(b for b in self.a['builds'] if b['name'] == build)
        self.W, self.H = assembly.plate_size(self.a)
        self.std = self.a['_std']
        self.hardware = hardware.placed(self.a)[build]
        feet = [p for p in self.hardware if 'foot' in hardware.piece(p.name)['shape']]
        self.z_table = min(p.z for p in feet) - max(hardware.piece(p.name)['height'] for p in feet)
        self.boards = []
        for q in self.b['_placed']:
            lv = hardware._levels(self.a, q)

            def to(x, y, zb, q=q, z=lv['board_top']):
                px, py = q.place(x, y)
                return (px, -py, z + zb)
            d = _board_data(q.repo, q.name, q.rev)
            self.boards.append(Board(q.repo, q.name, q.rev, d, to, lv['board_top']))
            self.boards[-1].q = q
        self.breadboards = []
        for bb in self.spec.get('breadboards', []):
            self.breadboards.append(dict(bb, data=json.load(open(os.path.join(repos.repo_dir(bb['repo']), 'Models', bb['model'] + '.json')))))
        self.enclosures = []
        for e in self.spec.get('boards', []):
            self.boards.append(self._extra(e))
        # a cart in its shell, standing in a card slot: the card is a board, the shell's two halves printed parts
        self.carts = []
        for e in self.spec.get('carts', []):
            import shells
            shell = json.load(open(os.path.join(repos.repo_dir(e['repo']), 'CAD', 'Parts', e['shell'], f"{e['shell']}.json")))
            g = shells.geometry(e['repo'], shell)
            if g['faults']:
                raise SystemExit(f"{e['shell']}: {'; '.join(g['faults'])}")
            d = _board_data(e['repo'], e['board'], e['rev'])
            x0, y0, x1, y1 = d['edge_box']
            # the shell's end wall rests on the slot's top (shells.py): the card's edge goes in by the rest of its length
            seat = (y1 - y0) - g['box'][3]
            q = self._extra(dict(e, place=dict(e['place'], how='slot', seat=round(seat, 4))))
            self.boards.append(q)
            self.carts.append(dict(e=e, g=g, board=q, seat=seat))

    def board(self, name, n=1):
        hits = [q for q in self.boards if q.name == name]
        if len(hits) < n:
            raise SystemExit(f'{self.build_name}: no board {name!r} number {n}')
        return hits[n - 1]

    # the boards the plate's data doesn't place ---------------------------------------------------------------------

    def _extra(self, e):
        d = _board_data(e['repo'], e['board'], e['rev'])
        how = e['place']
        if how['how'] == 'breadboard':
            bb = next(b for b in self.breadboards if b['name'] == how['breadboard'])
            m = bb['data']
            pitch, rows = m['pitch'], m['terminals']['rows']
            ch = m['terminals']['channel']

            def hole(col, row):
                """A tie point in the scene: the model's frame is centered, row A towards +y (the back), column 1 to +x."""
                i = rows.index(row)
                yy = (ch / 2 + (4 - i) * pitch) if i < 5 else -(ch / 2 + (i - 5) * pitch)
                xx = ((m['terminals']['columns'] + 1) / 2 - col) * pitch
                a = math.radians(bb.get('angle', 0))
                return (bb['center'][0] + xx * math.cos(a) - yy * math.sin(a), -bb['center'][1] + xx * math.sin(a) + yy * math.cos(a))
            pins = next(p for p in d['parts'] if p['ref'] == how['ref'])['pins']
            n = len(pins)
            (ax, ay), (bx, by) = pins['1'], pins[str(n)]
            (Ax, Ay), (Bx, By) = hole(how['first'], how['row']), hole(how['last'], how['row'])
            # the PCB's y points down as KiCad draws it: in the scene's frame its points are (x, -y)
            ang = math.atan2(By - Ay, Bx - Ax) - math.atan2(-(by - ay), bx - ax)
            c, s = math.cos(ang), math.sin(ang)
            z = bb['z'] + m['body']['size'][2] + how['lift'] + d['thickness']

            def to(x, y, zb):
                u, v = x - ax, -(y - ay)
                return (Ax + u * c - v * s, Ay + u * s + v * c, z + zb)
            return Board(e['repo'], e['board'], e['rev'], d, to, z, e.get('label'))
        if how['how'] == 'slot':
            # standing in a card slot, by the pins: the card's front (its parts' side) faces the slot's row of odd
            # pins, as pin 1 of its edge is on its front, and its edge's pin 1 end is at the slot's pin 1; its edge
            # goes seat into the slot, centered in it
            host = self.board(how['board'], how.get('n', 1))
            slot = host.parts[how['ref']]
            P = {k: host.to(*slot['pins'][k], 0) for k in ('1', '2', '39')}
            sub = lambda a, b: tuple(x - y for x, y in zip(a, b))
            unit = lambda v: tuple(x / math.hypot(*v) for x in v)
            axis, nrm = unit(sub(P['39'], P['1'])), unit(sub(P['1'], P['2']))
            # the card's x along the slot, up out of it, and its front: right-handed (axis x up = front), or the
            # card would have to be mirrored to fit
            if abs(axis[2]) > 1e-6 or math.dist((axis[1], -axis[0], 0), nrm) > 1e-6:
                raise SystemExit(f"scene.json: {e['board']} in {how['board']} {how['ref']}: the slot isn't flat, "
                                 "or its pins don't turn the card's front to its odd row")
            faces = {'east': (1, 0), 'west': (-1, 0), 'back': (0, 1), 'front': (0, -1)}
            if 'face' in how and math.dist(faces[how['face']], nrm[:2]) > 1e-6:
                raise SystemExit(f"scene.json: {e['board']}: faces {how['face']}, but the slot's pins turn it to {nrm[:2]}")
            mid = tuple((a + b) / 2 for a, b in zip(P['1'], P['2']))
            span = math.dist(P['1'], P['39'])
            top = host.to(*slot['pins']['1'], slot['height'])[2]
            fingers = next(p for p in d['parts'] if p['ref'] == how['edge'])['pad_places']
            fxs, fys = [x for x, _ in fingers], [y for _, y in fingers]
            fx = (min(fxs) + max(fxs)) / 2
            y_edge = d['edge_box'][3]
            if not 0 < y_edge - max(fys) < 8:
                raise SystemExit(f"{e['board']}: its edge's fingers aren't at its bottom edge")
            th, seat = d['thickness'], how['seat']

            def to(x, y, zb):
                a, n, h = x - fx + span / 2, zb + th / 2, top - seat + (y_edge - y)
                return (mid[0] + axis[0] * a + nrm[0] * n, mid[1] + axis[1] * a + nrm[1] * n, h)
            return Board(e['repo'], e['board'], e['rev'], d, to, None, e.get('label'))
        if how['how'] == 'table':
            x0, y0, x1, y1 = d['edge_box']
            g = self._base(e)
            ox, oy = how['at']                     # the enclosure's back-left corner on the plate's plan
            wall = (g['W'] - g['board_W']) / 2 if g else 0
            z_base = self.z_table + (self._base_lift() if g else 0)
            z = z_base + (g['floor'] + g['boss_height'] if g else 0) + d['thickness']

            def to(x, y, zb):
                return (ox + wall + (x - x0), -(oy + wall + (y - y0)), z + zb)
            board = Board(e['repo'], e['board'], e['rev'], d, to, z, e.get('label'))
            board.wall = wall
            if g:
                self.enclosures.append(dict(e=e, g=g, at=(ox, oy), board=board, z=z_base))
            return board
        raise SystemExit(f"scene.json: {e['board']}: place how {how['how']!r}?")

    def _base_lift(self):
        """How far an enclosure's base stands off the table: on the heads of the screws that come up through its floor
        (standards.json's enclosure stack), which stand proud, as the base has no countersink and no feet."""
        import hardware
        below = [hardware.piece(n) for n, _ in self.std['stacks']['enclosure']['below']]
        return max((p['head'][1] for p in below if p['shape'] == 'pan'), default=0)

    def _base(self, e):
        if not e.get('enclosure'):
            return None
        import bases
        spec = json.load(open(os.path.join(repos.repo_dir(e['repo']), 'CAD', 'Enclosures', e['board'], 'Base.json')))
        g = bases.geometry(e['repo'], e['board'], spec)
        g['_spec'] = spec
        return g

    # solids ---------------------------------------------------------------------------------------------------------

    def _flat_solid(self, fl):
        from build123d import BuildPart, BuildSketch, Circle, Locations, Mode, Polygon, extrude
        import solid as solidmod
        with BuildPart() as part:
            with BuildSketch():
                for outer, inner in solidmod.area(fl.outline, fl.h):
                    Polygon(*outer, align=None)
                    for r in inner:
                        Polygon(*r, align=None, mode=Mode.SUBTRACT)
                for x, y, d in fl.holes:
                    with Locations((x, fl.h - y)):
                        Circle(d / 2, mode=Mode.SUBTRACT)
                for cut in fl.cuts:
                    for o, _ in solidmod.area(cut, fl.h):
                        Polygon(*o, align=None, mode=Mode.SUBTRACT)
            extrude(amount=fl.thick)
        return part.part

    def _top_fit(self, q, path):
        """Where a top or an enclosure's top goes over a board, by matching its holes to the board's: (its data, its
        flat shape, whether it's turned a half turn, its offset on the plan), or None if it has no data file. Sets
        q.top_holes, the board's holes it's screwed over, on the plan (y to the front)."""
        import topdata
        if not os.path.exists(path):
            return None
        t = json.load(open(path))
        board_holes = [q.to(h['x'], h['y'], 0)[:2] for h in q.data['holes']]
        board_holes = [(x, -y) for x, y in board_holes]                 # the plan, y to the front
        # a top is drawn as its board sits in its data (its rot, clockwise looking down); this board may sit otherwise
        turn = q.flat_turn()
        board_rot = round(-turn[3]) % 360 if turn else 0
        half = (board_rot - t.get('rot', board_rot)) % 360
        if half not in (0, 180):
            raise SystemExit(f'{path}: drawn turned {t.get("rot")}, its board here {board_rot}: only a half turn is handled')
        fl = topdata.flat(t)
        W, H = t['size']
        at = [((W - x, H - y) if half else (x, y)) for x, y in (h['at'] for h in t['holes'])]
        best = None
        tx, ty = at[0]
        for bx, by in board_holes:
            ox, oy = bx - tx, by - ty
            n = sum(any(math.hypot(hx + ox - px, hy + oy - py) < 0.05 for px, py in board_holes) for hx, hy in at)
            if best is None or n > best[0]:
                best = (n, ox, oy)
        if best[0] < min(3, len(t['holes'])):
            raise SystemExit(f'{path}: lines up with its board on {best[0]} holes, not 3')
        # the board's holes the top is screwed over, on the plan (y to the front)
        q.top_holes = [(px, py) for px, py in board_holes
                       if any(math.hypot(hx + best[1] - px, hy + best[2] - py) < 0.05 for hx, hy in at)]
        return t, fl, half, best[1], best[2]

    def _top(self, q, path, z):
        """A top or an enclosure's top over a board, placed by matching its holes to the board's."""
        from build123d import Pos, Rot
        fit = self._top_fit(q, path)
        if fit is None:
            return None
        t, fl, half, ox, oy = fit
        W = t['size'][0]
        s = self._flat_solid(fl)                       # y up, from the top's front-left corner
        if half:
            s = Pos(W, fl.h, 0) * Rot(0, 0, 180) * s
        return Pos(ox, -(fl.h + oy), z) * s

    def tops(self):
        """[(label, solid)]: each board's top, and each enclosure's top."""
        out = []
        for q in self.boards:
            if getattr(q, 'q', None) is not None:
                p = os.path.join(repos.repo_dir(q.repo), 'CAD', 'Tops', q.name, f'Rev {q.rev}', f'{q.name} Top.json')
                s = self._top(q, p, q.z_top + self.std['standoff'])
                if s is not None:
                    out.append((f'{q.label} top', s))
        for en in self.enclosures:
            q = en['board']
            s = self._top(q, self._enclosure_top(q), q.z_top + self.std['standoff'])
            if s is not None:
                out.append((f'{q.label} enclosure top', s))
        return out

    def _tops_over(self):
        """[(board, its top's data file, what to call the top)]: each board's top and each enclosure's top, as tops()
        places them."""
        out = []
        for q in self.boards:
            if getattr(q, 'q', None) is not None:
                out.append((q, os.path.join(repos.repo_dir(q.repo), 'CAD', 'Tops', q.name, f'Rev {q.rev}', f'{q.name} Top.json'),
                            f'{q.label} top'))
        for en in self.enclosures:
            out.append((en['board'], self._enclosure_top(en['board']), f"{en['board'].label} enclosure top"))
        return [(q, p, l) for q, p, l in out if os.path.exists(p)]

    def top_printed(self):
        """([placed], [fault]): the printed parts a top's data calls for, each in its hole or opening in the top, over
        the switch or switches it presses. A top's data says what each of its holes is for, and a hole for a printed
        part says so by name ('the reset button, under the printed Reset Button', 'a push switch, under a printed
        Button'); an opening the top's spec cuts for one says it in its why ('the printed D-pad over SW1 to SW4'). The
        part is that name's data file: the board's own, beside its enclosure (CAD/Enclosures/<board>/Button.json), or
        else the machine's (CAD/Parts/Reset Button/Reset Button.json). It is centered on its hole or opening as the top
        is cut, which the KiCad repositories' Tools/cad/tops.py centered on the switch, and turned as the top is; its
        data's z 0, its underside, rests on the switch's measured top (on the tallest of the switches under an
        opening). Each placed part is a dict: label, solid, the part's name, its board, the top's label, the switches'
        references, and the heights of the top's underside and its upper face. A part named that has no data file, or
        no switch under it, is a fault; so is a part a top's data names that the board's revision isn't listed for."""
        from build123d import Pos, Rot
        from printed import printed
        from shapely.geometry import Point, Polygon, box as shapely_box
        from shapely.ops import unary_union
        placed, faults = [], []
        for q, path, top_label in self._tops_over():
            fit = self._top_fit(q, path)
            if fit is None:
                continue
            t, fl, half, ox, oy = fit
            W, H = t['size']
            z_under = q.z_top + self.std['standoff']
            z_face = z_under + t.get('sheet', self.std['sheet'])

            def scene_xy(x, y):
                """A point on the top as its data draws it (from its back-left corner, y to the front) in the scene."""
                px, py = ((W - x, H - y) if half else (x, y))
                return ox + px, -(oy + py)

            def on_top(X, Y):
                """scene_xy turned back: a point in the scene on the top as its data draws it."""
                px, py = X - ox, -Y - oy
                return ((W - px, H - py) if half else (px, py))

            wanted = []                           # (what it's for, the part's name, center on the top, its shape there)
            for h in t.get('holes', []):
                m = PRINTED.search(h.get('for', ''))
                if m and not h.get('mount'):
                    wanted.append((h['for'], m.group(1), h['at'], Point(*h['at']).buffer(h['d'] / 2)))
            for o in t.get('spec', {}).get('openings', []):
                m = PRINTED.search(o.get('why', ''))
                if not m:
                    continue
                name = (o.get('cross') or {}).get('name') or o.get('name')
                cut = next((c for c in t.get('openings', []) if c.get('for') == name), None)
                if cut is None:
                    faults.append(f"{top_label}: its spec's opening for the printed {m.group(1)} ({name}) isn't among its openings")
                    continue
                b = cut['box']
                shape = unary_union([Polygon(ring[0], ring[1:]) for ring in cut['cut']['pieces']]) if cut.get('cut') \
                    else shapely_box(*b)
                wanted.append((o['why'], m.group(1), [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2], shape))
            for why, name, (cx, cy), shape in wanted:
                f = _printed_file(q.repo, q.name, name)
                if f is None:
                    faults.append(f"{top_label}: '{why}', but there's no printed part named {name!r} beside the board's "
                                  f"enclosure or in CAD/Parts")
                    continue
                d = json.load(open(f))
                if 'revs' in d and q.rev not in d['revs']:
                    faults.append(f"{top_label}: '{why}', but {d['name']} is for Rev {', '.join(d['revs'])}, not {q.rev}")
                    continue
                # the switches under it: a part on the board's top whose middle (its top, body or pads, as tops.py
                # centers a hole) is inside the hole or the opening, as the top lies over the board
                X, Y = scene_xy(cx, cy)
                under = []
                for p in q.data['parts']:
                    if p.get('side') != 'F' or not p.get('height'):
                        continue
                    for b in (p.get('top'), p.get('body'), p.get('pads')):
                        if isinstance(b, list) and len(b) == 4:
                            mx, my, _ = q.to((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, 0)
                            if shape.contains(Point(*on_top(mx, my))):
                                under.append(p)
                            break
                if not under:
                    faults.append(f"{top_label}: '{why}', but no switch is under it")
                    continue
                z = q.z_top + max(p['height'] for p in under)
                s = printed.solid(d)
                if half:
                    s = Rot(0, 0, 180) * s
                refs = [p['ref'] for p in under]
                placed.append({'label': f"{q.label}: {d['name']} over {', '.join(refs)}", 'solid': Pos(X, Y, z) * s,
                               'name': d['name'], 'board': q.label, 'top': top_label, 'refs': refs,
                               'z_under': z_under, 'z_face': z_face, 'z': z, 'top_at': (q, path, z_under)})
        return placed, faults

    def top_printed_parts(self):
        """[(label, solid)]: the printed parts in the tops' holes and openings (top_printed)."""
        return [(p['label'], p['solid']) for p in self.top_printed()[0]]

    def top_printed_faults(self):
        """[str]: top_printed's faults, and each placed part against its top: it must pass through the top without
        touching it (its hole or opening is cut round it) and stand above the top's upper face, where a finger presses
        it; its flange, under the top, keeps it in."""
        placed, faults = self.top_printed()
        tops = {}
        for p in placed:
            bb = p['solid'].bounding_box()
            if p['top_at'][:2] not in tops:
                tops[p['top_at'][:2]] = self._top(*p['top_at'])
            top = tops[p['top_at'][:2]]
            touch = (p['solid'] & top).volume
            if touch > 0.01:
                faults.append(f"{p['label']}: overlaps {p['top']} by {touch:.2f} mm³: its hole or opening doesn't go round it")
            if bb.max.Z <= p['z_face'] + 0.01:
                faults.append(f"{p['label']}: its top is {p['z_face'] - bb.max.Z:.2f} mm under {p['top']}'s upper face, "
                              f"out of a finger's reach")
            if bb.min.Z >= p['z_under']:
                faults.append(f"{p['label']}: it lies wholly above {p['top']}'s underside, on nothing")
        return faults

    def plate_layers(self):
        import plate as platemod
        from build123d import Pos
        pl = self._flat_solid(platemod.flat(self.a))
        sheet = self.std['sheet']
        return [(f'the plate, layer {i + 1}', Pos(0, -self.H, i * sheet) * pl) for i in range(self.a['plate']['layers'])]

    def printed_parts(self):
        """[(label, solid)]: the Corners and the printed parts the plate's data outlines (the Cable Bridge, the Center
        Support's Retainer); a part a board holds (a video adapter's holder) is the adapters' business."""
        from build123d import Plane, Pos, mirror
        from printed import printed
        import hardware
        out = []
        W, H = self.W, self.H
        cs = printed.solid(json.load(open(os.path.join(repos.repo_dir(self.repo), 'CAD', 'Parts', 'Corner', 'Corner.json'))))
        for mx, my, X, Y in ((False, False, 0, -H), (True, False, W, -H), (False, True, 0, 0), (True, True, W, 0)):
            s = mirror(cs, Plane.YZ) if mx else cs
            s = mirror(s, Plane.XZ) if my else s
            out.append(('a Corner', Pos(X, Y, 0) * s))
        for p in self.a.get('printed_parts', []):
            if p['name'] == 'Corner' or self.build_name not in p['builds'] or 'outline' not in p or not p.get('holes'):
                continue
            for name in [p['name']] + [n for n in hardware.DATA['parts'] if n.startswith(p['name'] + ' ')]:
                f = [x for x in _glob(self.repo, f"CAD/Parts/*/{name}.json")]
                if not f:
                    continue
                d = json.load(open(f[0]))
                lv, off = hardware.DATA['parts'][name]['z0']
                z = hardware._levels(self.a)[lv] + off
                (ax, ay), (sw, sh) = p['outline']['at'], p['outline']['size']
                if 'centre' in d.get('frame', ''):
                    at = Pos(ax + sw / 2, -(ay + sh / 2), z)
                else:                                    # from its front-left corner, y towards the back
                    at = Pos(ax, -(ay + sh), z)
                out.append((name, at * printed.solid(d)))
        return out

    def _enclosure_top(self, q):
        return os.path.join(repos.repo_dir(q.repo), 'CAD', 'Enclosures', q.name, f'Rev {q.rev}', 'Top.json')

    def _enclosure_pieces(self, en):
        """([Piece], [fault]) of one enclosure: what holds it together, as its base's drawing counts it (the KiCad
        repositories' Tools/cad/bases.py hardware(), from standards.json's enclosure stack), at each boss that stack
        counts. From the bottom up: the stack's 'below', the screw up through the base's floor and boss and the board,
        its head against the base's underside; then its 'above', the standoff on the board, the enclosure top, and the
        screw on it. A counted boss with no hole in the enclosure's top over it is a fault, and so is a hole in the top
        with no counted boss under it."""
        import bases, hardware
        q, g = en['board'], en['g']
        hw = bases.hardware(g, self.std)
        if self._top_fit(q, self._enclosure_top(q)) is None:
            q.top_holes = []
        ox, oy = en['at']
        out, faults, used = [], [], set()
        for i in hw['counted']:
            ref, bx, by = g['bosses'][i - 1][:3]
            x, y = round(ox + bx, 4), round(oy + by, 4)
            put = lambda name, z, up, why: out.append(hardware.Piece(name, hardware.piece(name)['model'], x, y, round(z, 4), up, f'{q.label} enclosure: {why}'))
            for name, n in hw['below']:
                if hardware.piece(name)['shape'] != 'pan':
                    raise SystemExit(f"standards.json: the enclosure stack's {name} can't be placed under the base")
                for _ in range(n):
                    put(name, en['z'], False, 'up through the base')
            z = q.z_top
            for name, n in hw['above']:
                if hardware.piece(name)['shape'] == 'standoff':
                    for _ in range(n):
                        put(name, z, True, 'on the board')
                        z += hardware.piece(name)['length']
            over = [k for k, (px, py) in enumerate(q.top_holes) if math.hypot(px - x, py - y) < hardware.NEAR]
            if over:
                used.update(over)
                z += self.std['sheet']
            else:
                faults.append(f"{q.label}: the base's hole {i} ({ref}) takes the enclosure stack, but the enclosure's top has no hole over it")
            for name, n in hw['above']:
                p = hardware.piece(name)
                if p['shape'] == 'standoff':
                    continue
                if p['shape'] != 'pan':
                    raise SystemExit(f"standards.json: the enclosure stack's {name} can't be placed on the top")
                for _ in range(n):
                    put(name, z, True, 'on top')
        for k, (px, py) in enumerate(q.top_holes):
            if k not in used:
                faults.append(f"{q.label}: the enclosure's top has a hole at ({px:g}, {py:g}) with no counted boss under it")
        return out, faults

    def enclosure_hardware(self):
        """[Piece]: what holds each enclosure together, its base's drawing's hardware (_enclosure_pieces)."""
        return [p for en in self.enclosures for p in self._enclosure_pieces(en)[0]]

    def enclosure_faults(self):
        """[str]: each enclosure's pieces against its base's drawing's count, and its counted bosses against its top's
        holes; none when they agree."""
        import bases
        out = []
        for en in self.enclosures:
            pieces, faults = self._enclosure_pieces(en)
            out += faults
            want = collections.Counter(dict(bases.hardware(en['g'], self.std)['rows']))
            have = collections.Counter(p.name for p in pieces)
            for name in sorted(set(want) | set(have)):
                if want[name] != have[name]:
                    out.append(f"{en['board'].label} enclosure: the base's drawing counts {want[name]} × {name}, {have[name]} placed")
        return out

    def cart_shells(self, boards=None):
        """[(label, solid)]: each cart's shell (or only those round the boards named, by their labels), its two halves
        round the card (shells.py's frame: x right and y up from the card's top-left corner, z out of its front, 0 in
        the card's middle), stood with the card in its slot."""
        import shells
        from build123d import Pos
        out = []
        for c in self.carts:
            q, g = c['board'], c['g']
            if boards is not None and q.label not in boards:
                continue
            x0, y0 = q.data['edge_box'][:2]
            for half, s in shells.solids(g).items():
                out.append((f"{c['e']['shell']} {half}", q.place(Pos(x0, -y0, -g['b2']) * s)))
        return out

    def hardware_solids(self):
        import hardware
        from build123d import Pos, Rot
        out = []
        for p in self.hardware + self.enclosure_hardware():
            s = Rot(0, 0, p.angle) * hardware._solid(hardware.piece(p.name))
            if not p.up:
                s = Rot(180, 0, 0) * s
            out.append((f'{p.name} ({p.why})', Pos(p.x, -p.y, p.z) * s))
        return out

    def breadboard_solids(self):
        from build123d import Box, Pos, Rot
        out = []
        for bb in self.breadboards:
            sx, sy, sz = bb['data']['body']['size']
            out.append((f"the {bb['name']} breadboard", Pos(bb['center'][0], -bb['center'][1], bb['z'] + sz / 2) * Rot(0, 0, bb.get('angle', 0)) * Box(sx, sy, sz)))
        return out

    def enclosure_bases(self):
        import bases
        from build123d import Pos
        out = []
        for en in self.enclosures:
            g = en['g']
            ox, oy = en['at']
            out.append((f"{en['board'].label} enclosure base", Pos(ox, -(oy + g['H']), en['z']) * bases.solid(g)))
        return out

    def video_adapters(self):
        """[(label, holder, model file, (x, y, z), R)]: the pico9918's video adapter each board is built with (its
        default, by the KiCad repositories' Tools/cad/adapters.json), in its printed holder, for the pictures, on a
        board lying flat or standing in a slot (the DEV's VGA Card). The model goes at (x, y, z), turned by R (3 x 3):
        the board's own turn, then the adapter's turn about the board's face (adapters.scene's pose.angle). The cables'
        fit takes them from the adapters' own solids (tools/cables.py)."""
        import adapters
        out = []
        for q in self.boards:
            for e in adapters._entries(q.repo):
                if e['board'] != q.name or q.rev not in e['revs']:
                    continue
                pose, brd, hold, ad, x = adapters.scene(q.repo, e, q.rev, e['default'])
                Rb, _ = _affine(lambda X, Y, Z: q.to(X, -Y, Z))
                c, s = math.cos(math.radians(pose.angle)), math.sin(math.radians(pose.angle))
                Rz = ((c, -s, 0), (s, c, 0), (0, 0, 1))
                R = [[sum(Rb[i][k] * Rz[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
                path = os.path.join(repos.repo_dir(q.repo), 'Models', f'{pose.model}.step')
                out.append((f'{q.label}: the {pose.holder}', q.place(hold), path, q.to(pose.x, pose.y, pose.z), R))
        return out

    def solids(self, near=None, skip=()):
        """[(label, solid)] of everything a cable must clear; only what is within 3 mm of near (a bounding box)."""
        out = self.plate_layers() + self.printed_parts() + self.top_printed_parts() + self.hardware_solids() + \
            self.tops() + self.breadboard_solids() + self.enclosure_bases() + self.cart_shells()
        for q in self.boards:
            out.append((q.label, q.solid()))
            for p in q.data['parts']:
                if (q.label, p['ref']) in skip:
                    continue
                s = q.bands(p, near)
                if s is not None:
                    out.append((f"{q.label} {p['ref']}", s))
        if near is not None:
            out = [(l, s) for l, s in out if s is not None and _near(s, near)]
        return out


def _glob(repo, pat):
    import glob
    return sorted(glob.glob(os.path.join(repos.repo_dir(repo), pat)))


# a printed part named in a top's data: 'under the printed Reset Button', 'under a printed Button', 'the printed D-pad
# over SW1 to SW4'; its name is the capitalized words after 'printed'
PRINTED = re.compile(r'\bprinted ([A-Z][\w-]*(?: [A-Z][\w-]*)*)')


def _printed_file(repo, board, name):
    """The data file of a printed part a top names: the board's own, beside its enclosure, else the machine's in
    CAD/Parts. Names are matched without regard to case ('D-pad' is D-Pad.json). None when there's none."""
    for pat in (f'CAD/Enclosures/{board}/*.json', 'CAD/Parts/*/*.json'):
        for f in _glob(repo, pat):
            if os.path.splitext(os.path.basename(f))[0].lower() == name.lower() and \
                    json.load(open(f)).get('kind') == 'printed part':
                return f
    return None


def _near(s, box, grow=3):
    b = s.bounding_box()
    return not (b.max.X < box.min.X - grow or b.min.X > box.max.X + grow or b.max.Y < box.min.Y - grow or
                b.min.Y > box.max.Y + grow or b.max.Z < box.min.Z - grow or b.min.Z > box.max.Z + grow)


def _varied(spec, variant, key):
    """scene.json's spec of a build, changed for one picture (a tour stop's close-up, tools/tours.py): variant's
    'lift', {label: mm}, raises each of those cards standing in a slot that far out of it; its 'leave_out', [label],
    leaves those boards out. Every label must be one of the boards scene.json places."""
    lift, out = variant.get('lift', {}), set(variant.get('leave_out', []))
    boards = spec.get('boards', [])
    labels = [e.get('label') or e['board'] for e in boards]
    for name in list(lift) + sorted(out):
        if name not in labels:
            raise SystemExit(f'{key}: the variant names {name!r}, which scene.json doesn\'t place')
    for name in lift:
        e = boards[labels.index(name)]
        if e['place']['how'] != 'slot':
            raise SystemExit(f"{key}: the variant lifts {name}, which doesn't stand in a slot")
    kept = []
    for e, name in zip(boards, labels):
        if name in out:
            continue
        if name in lift:
            e = dict(e, place=dict(e['place'], seat=e['place']['seat'] - lift[name]))
        kept.append(e)
    return dict(spec, boards=kept)


def load(repo, plate, build, variant=None):
    """The build's Scene; with variant, the build as one picture changes it (_varied)."""
    return Scene(repo, plate, build, variant)
