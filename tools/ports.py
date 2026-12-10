"""The Ports section's diagrams: what plugs into each build, drawn from the boards' data.

  python3 tools/build.py ports [BUILD ...]

Each build is drawn in plan, to scale, as tools/scene.py places it: the plate's outline, each board's outline and every
part's courtyard faint, so the keys and chips read, and the ports in use filled. Round it, out past the edge each port
faces, a tile for what plugs in, drawn as the cartridge symbols are (AC6502-VCS Tools/cad/symbols.py: white on ink, the
same icons), and its name under or over it; a line from each port to its tile, square-cornered, the lines kept from
crossing. tools/ports.json says which ports each build shows and what goes in them.

Writes site/public/img/ports/<build>.svg, and the build's ports.diagram in site/data/builds/<build>.json (site_entry). Its words are Bebas Neue's own outlines (site/public/fonts), so the SVG needs
no font as an <img>.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repos

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = json.load(open(os.path.join(HERE, 'ports.json')))
OUT = os.path.join(repos.WWW, 'site', 'public', 'img', 'ports')
FONT = os.path.join(repos.WWW, 'site', 'public', 'fonts', 'BebasNeue-Regular.woff2')
INK, PAPER, PLATE, FAINT = '#16202c', '#ffffff', '#9aa3ad', '#c9d0d7'

# sizes, in the drawing's millimetres (the plate's)
TILE = 32.0         # a tile's side
GAP = 8.0           # the least space between two tiles, or two names, in a row
OUTSIDE = 40.0      # from the plate's edge to the near side of the tiles
CAP = 8.0           # the names' cap height
LANE = 5.0          # between two lines' lanes
SCALE = 1.8         # pixels a mm on the page, the same for every build, so their tiles and names are one size


def n(v):
    return f'{v:.2f}'.rstrip('0').rstrip('.')


# ---------------------------------------------------------------------------------------------------------------------
# icons: symbols.py's, drawn on its 7.2 tile, and three it has no need of

def icon(name, c=PAPER):
    s = f'fill="none" stroke="{c}" stroke-width="0.42" stroke-linecap="round" stroke-linejoin="round"'
    f = f'fill="{c}"'
    return {
        'screen': f'<rect x="1.7" y="1.5" width="3.8" height="2.7" rx="0.35" {s}/><path d="M2.7 5.1h1.8M3.6 4.2v0.9" {s}/>',
        'speaker': f'<path d="M1.6 2.4h0.9l1.1-0.9v3.2l-1.1-0.9h-0.9z" {f}/><path d="M4.4 2.3q0.6 0.8 0 1.6M5.2 1.7q1.1 1.4 0 2.8" {s}/>',
        'joystick': f'<circle cx="3.6" cy="1.7" r="0.75" {f}/><path d="M3.6 2.4v1.6" {s}/><path d="M1.9 5.2v-1.1h3.4v1.1z" {s}/>',
        'key': f'<rect x="1.8" y="1.4" width="3.6" height="3.5" rx="0.5" {s}/><rect x="2.4" y="1.7" width="2.4" height="2.2" rx="0.35" {s}/>',
        'serial port': f'<path d="M1.3 2.2h4.6l-0.6 2.7H1.9z" {s}/>' + ''.join(
            f'<circle cx="{x}" cy="{y}" r="0.24" {f}/>' for y, xs in ((3.1, (2.2, 2.9, 3.6, 4.3, 5.0)), (4.05, (2.55, 3.25, 3.95, 4.65))) for x in xs),
        'cartridge': f'<path d="M2 1.2h3.2v3.1h-0.5v0.9h-2.2v-0.9H2z" {s}/><path d="M2.7 2.1h1.8" {s}/>',
        'computer': f'<rect x="2" y="1.5" width="3.2" height="2.3" rx="0.3" {s}/><path d="M1.2 4.9l0.6-0.8h3.6l0.6 0.8z" {s}/>',
        'power': f'<path d="M2.8 1.2v1.1M4.4 1.2v1.1" {s}/><path d="M2.1 2.3h3v1.2a1.5 1.5 0 0 1-3 0z" {s}/><path d="M3.6 5v1" {s}/>',
        'network': f'<rect x="2.8" y="1.2" width="1.6" height="1.3" rx="0.2" {s}/><rect x="1.2" y="4.2" width="1.6" height="1.3" rx="0.2" {s}/>'
                   f'<rect x="4.4" y="4.2" width="1.6" height="1.3" rx="0.2" {s}/><path d="M3.6 2.5v0.9M2 4.2v-0.8h3.2v0.8" {s}/>',
    }[name]


# ---------------------------------------------------------------------------------------------------------------------
# words, as outlines

class Font:
    def __init__(self, path):
        from fontTools.ttLib import TTFont
        f = TTFont(path)
        self.gs, self.cmap = f.getGlyphSet(), f.getBestCmap()

    def text(self, s, x, y, cap, anchor='middle', fill=INK):
        """s as a path, its capitals cap tall on the baseline y; and its width."""
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.pens.transformPen import TransformPen
        b = BoundsPen(self.gs)
        self.gs[self.cmap[ord('E')]].draw(b)
        k = cap / b.bounds[3]

        def run(pen, x0):
            for ch in s:
                g = self.gs[self.cmap[ord(ch)]]
                g.draw(TransformPen(pen, (k, 0, 0, -k, x0, y)))
                x0 += g.width * k
            return x0
        w = run(BoundsPen(self.gs), 0)
        left = x - {'start': 0, 'middle': w / 2, 'end': w}[anchor]
        pen = SVGPathPen(self.gs, n)
        run(pen, left)
        return f'<path d="{pen.getCommands()}" fill="{fill}"/>', w


# ---------------------------------------------------------------------------------------------------------------------
# the machine in plan: the plate's frame, x right and y to the front, mm

def _plan(sc):
    """(lines, boxes, bounds): the plate's outline, each board's outlines, and every part's courtyard on a board
    lying flat, in the plate's frame; each board's parts as {ref: box}; and the drawing's box."""
    out = []
    W, H = sc.W, sc.H
    seen = [(0, 0), (W, H)]
    out.append(f'<rect x="0" y="0" width="{n(W)}" height="{n(H)}" rx="6" fill="none" stroke="{PLATE}" stroke-width="0.8"/>')
    for _, s in sc.enclosure_bases():
        b = s.bounding_box()
        out.append(f'<rect x="{n(b.min.X)}" y="{n(-b.max.Y)}" width="{n(b.max.X - b.min.X)}" height="{n(b.max.Y - b.min.Y)}" '
                   f'rx="4" fill="none" stroke="{PLATE}" stroke-width="0.8"/>')
        seen += [(b.min.X, -b.max.Y), (b.max.X, -b.min.Y)]
    parts = {}
    for q in sc.boards:
        to = lambda x, y: (q.to(x, y, 0)[0], -q.to(x, y, 0)[1])
        a, b = q.to(0, 0, 0), q.to(0, 0, 1)
        flat = abs(b[2] - a[2]) > 0.5                   # lying flat, or standing in a slot
        for poly in q.data['outlines']:
            pts = [to(x, y) for x, y in poly]
            seen += pts
            out.append('<path d="M' + 'L'.join(f'{n(x)} {n(y)}' for x, y in pts) + f'Z" fill="none" stroke="{INK}" stroke-width="0.6"/>')
        mine = parts.setdefault(q.label, {})
        for p in q.data['parts']:
            box = p.get('courtyard') or p.get('body') or p.get('pads')
            # the part as a box up from the board by its height, seen from above: a card standing in a slot shows
            # its parts' tops, where its flat outline would be a line; a measured part is its profile's 1 mm bands
            if box:
                h = max(p.get('height') or 0.0, 1.0)
                c = [q.to(x, y, z) for x in (box[0], box[2]) for y in (box[1], box[3]) for z in (0.0, h)]
            elif p.get('profile'):
                c = [q.to(x, y, zz) for z, (x0, y0, x1, y1) in p['profile'] for x in (x0, x1) for y in (y0, y1)
                     for zz in (z, z + 1)]
            elif p.get('pad_places'):
                # nothing measured but its pads (a part with no model): a box round them, 2 mm out, 10 mm tall
                xs, ys = [x for x, _ in p['pad_places']], [y for _, y in p['pad_places']]
                c = [q.to(x, y, z) for x in (min(xs) - 2, max(xs) + 2) for y in (min(ys) - 2, max(ys) + 2) for z in (0.0, 10.0)]
            else:
                continue
            xs, ys = [v[0] for v in c], [-v[1] for v in c]
            r = (min(xs), min(ys), max(xs), max(ys))
            mine[p['ref']] = r
            if flat and p.get('side', 'F') == 'F':
                out.append(f'<rect x="{n(r[0])}" y="{n(r[1])}" width="{n(r[2] - r[0])}" height="{n(r[3] - r[1])}" '
                           f'fill="none" stroke="{FAINT}" stroke-width="0.3"/>')
    for label, hold, *_ in sc.video_adapters():
        b = hold.bounding_box()
        parts.setdefault('adapters', {})[label.split(': the ')[1]] = (b.min.X, -b.max.Y, b.max.X, -b.min.Y)
    xs, ys = [x for x, _ in seen], [y for _, y in seen]
    return out, parts, (min(xs), min(ys), max(xs), max(ys))


# ---------------------------------------------------------------------------------------------------------------------
# the diagram

def _side(box, bounds):
    """The drawing's edge nearest a port: back, front, left or right."""
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    x0, y0, x1, y1 = bounds
    return min((('back', y - y0), ('front', y1 - y), ('left', x - x0), ('right', x1 - x)), key=lambda t: t[1])[0]


def _spread(want, half):
    """Positions as near want (sorted) as they can be, each two neighbours at least their halves apart; then each put
    straight over its port where its neighbours leave room, so that a line that would only jog is straight."""
    pos = list(want)
    room = lambda i: half[i - 1] + half[i]
    for _ in range(400):
        moved = False
        for i in range(1, len(pos)):
            d = pos[i] - pos[i - 1]
            if d < room(i) - 1e-6:
                push = (room(i) - d) / 2
                pos[i - 1] -= push
                pos[i] += push
                moved = True
        if not moved:
            break
    for i in range(len(pos)):
        if (i == 0 or want[i] - pos[i - 1] >= room(i)) and (i == len(pos) - 1 or pos[i + 1] - want[i] >= room(i + 1)):
            pos[i] = want[i]
    return pos


def diagram(name):
    import scene
    import assemble
    repo, plate, build = assemble.BUILDS[name]
    sc = scene.load(repo, plate, build)
    plan, parts, bounds = _plan(sc)
    X0, Y0, X1, Y1 = bounds
    font = Font(FONT)
    spec = SPEC['builds'][name]
    ports = []
    for k, p in enumerate(spec['ports']):
        boxes = []
        for a in p['at']:
            if 'adapter' in a:
                boxes.append(parts['adapters'][a['adapter']])
            else:
                boxes.append(parts[a['board']][a['ref']])
        side = p.get('side') or _side(boxes[0], bounds)
        if p.get('end'):                                # only the end of a part facing the side: a module's socket
            e = p['end']
            boxes = [{'back': (b[0], b[1], b[2], b[1] + e), 'front': (b[0], b[3] - e, b[2], b[3]),
                      'left': (b[0], b[1], b[0] + e, b[3]), 'right': (b[2] - e, b[1], b[2], b[3])}[side] for b in boxes]
        ports.append(dict(p, boxes=boxes, side=side, k=k))
    fill, lines, tiles = [], [], []
    for p in ports:
        for b in p['boxes']:
            fill.append(f'<rect x="{n(b[0])}" y="{n(b[1])}" width="{n(b[2] - b[0])}" height="{n(b[3] - b[1])}" fill="{INK}"/>')
    lo_x, lo_y, hi_x, hi_y = bounds
    for side in ('back', 'front', 'left', 'right'):
        group = [p for p in ports if p['side'] == side]
        if not group:
            continue
        across = side in ('back', 'front')      # the tiles in a row along x, or a column along y
        # where along the edge each port is: the middle of its boxes, and where its line leaves each box
        for p in group:
            p['at_edge'] = [((b[0] + b[2]) / 2 if across else (b[1] + b[3]) / 2) for b in p['boxes']]
            p['want'] = sum(p['at_edge']) / len(p['at_edge'])
        group.sort(key=lambda p: p['want'])
        # each tile's half of the room it needs along the edge: its name's width in a row, its name's height in a column
        half = [(max(TILE, font.text(p['name'].upper(), 0, 0, CAP)[1]) + GAP) / 2 if across else (TILE + CAP * 1.6 + GAP) / 2
                for p in group]
        pos = _spread([p['want'] for p in group], half)
        out = {'back': -1, 'front': 1, 'left': -1, 'right': 1}[side]
        edge = {'back': Y0, 'front': Y1, 'left': X0, 'right': X1}[side]
        near = edge + out * OUTSIDE                    # the tiles' near side
        # each line's lane, between the plate and the tiles: those that turn furthest get the lanes nearest the plate,
        # turning away from the middle, so that no two lines cross
        turns = sorted(range(len(group)), key=lambda i: -abs(pos[i] - group[i]['want']))
        lanes = {}
        left = [i for i in turns if pos[i] < group[i]['want'] - 0.5]
        right = [i for i in turns if pos[i] > group[i]['want'] + 0.5]
        for seq in (sorted(left, key=lambda i: group[i]['want']), sorted(right, key=lambda i: -group[i]['want'])):
            for j, i in enumerate(seq):
                lanes[i] = edge + out * (OUTSIDE / 2 - LANE * (len(seq) - 1) / 2 + LANE * j)
        for i, p in enumerate(group):
            t = pos[i]
            lane = lanes.get(i, edge + out * OUTSIDE / 2)
            # where each line meets the tile: one port's line its middle; a port of several sockets one line each,
            # straight from a socket under the tile, else at the tile's nearer side, so the lines never join
            ends = [t] * len(p['boxes'])
            if len(p['boxes']) > 1:
                reach = TILE / 2 - 4
                ends = [min(max(a, t - reach), t + reach) for a in p['at_edge']]
            for b, a, e in zip(p['boxes'], p['at_edge'], ends):
                start = {'back': b[1], 'front': b[3], 'left': b[0], 'right': b[2]}[side]
                lo, hi = (b[0], b[2]) if across else (b[1], b[3])
                if lo + 1 <= e <= hi - 1:
                    a = e                               # the tile is over its socket: the line leaves it straight
                if abs(a - e) < 0.01:
                    d = f'M{n(a)} {n(start)}V{n(near)}' if across else f'M{n(start)} {n(a)}H{n(near)}'
                elif across:
                    d = f'M{n(a)} {n(start)}V{n(lane)}H{n(e)}V{n(near)}'
                else:
                    d = f'M{n(start)} {n(a)}H{n(lane)}V{n(e)}H{n(near)}'
                lines.append(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="0.8" stroke-linejoin="round"/>')
            # the tile, and its name beyond it
            if across:
                x0, y0 = t - TILE / 2, near if out > 0 else near - TILE
            else:
                x0, y0 = (near if out > 0 else near - TILE), t - TILE / 2
            k = TILE / 7.2
            tiles.append(f'<rect x="{n(x0)}" y="{n(y0)}" width="{n(TILE)}" height="{n(TILE)}" rx="{n(0.9 * k)}" fill="{INK}"/>'
                         f'<g transform="translate({n(x0)} {n(y0)}) scale({n(k)})">{icon(p["icon"])}</g>')
            if side == 'back':
                word, w = font.text(p['name'].upper(), t, y0 - CAP * 0.6, CAP)
                top = y0 - CAP * 1.6
                lo_y = min(lo_y, top)
            elif side == 'front':
                word, w = font.text(p['name'].upper(), t, y0 + TILE + CAP * 1.6, CAP)
                hi_y = max(hi_y, y0 + TILE + CAP * 2)
            else:
                word, w = font.text(p['name'].upper(), x0 + TILE / 2, y0 + TILE + CAP * 1.45, CAP)
                hi_y = max(hi_y, y0 + TILE + CAP * 2)
            tiles.append(word)
            lo_x, hi_x = min(lo_x, x0, t - w / 2), max(hi_x, x0 + TILE, t + w / 2)
            lo_y, hi_y = min(lo_y, y0), max(hi_y, y0 + TILE)
    m = 4
    vb = (lo_x - m, lo_y - m, hi_x - lo_x + 2 * m, hi_y - lo_y + 2 * m)
    title = spec.get('alt', f'What plugs into the {name}')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{" ".join(n(v) for v in vb)}" '
           f'width="{n(vb[2] * SCALE)}" height="{n(vb[3] * SCALE)}">'
           f'<!-- Made by tools/ports.py from tools/ports.json and the boards\' data. Edit those, not this file. -->'
           f'<title>{title}</title>' + ''.join(plan) + ''.join(lines) + ''.join(fill) + ''.join(tiles) + '</svg>\n')
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f'{name.lower()}.svg')
    with open(path, 'w') as f:
        f.write(svg)
    return path, vb


def site_entry(name, vb):
    """The build's ports.diagram in site/data/builds/<build>.json: the drawing, its size and its alt from ports.json."""
    path = os.path.join(repos.WWW, 'site', 'data', 'builds', f'{name.lower()}.json')
    d = json.load(open(path))
    d['ports']['diagram'] = {'file': f'ports/{name.lower()}.svg', 'width': round(vb[2] * SCALE), 'height': round(vb[3] * SCALE),
                             'alt': SPEC['builds'][name].get('alt', f'What plugs into the {name}')}
    with open(path, 'w') as f:
        json.dump(d, f, indent=2, ensure_ascii=False)
        f.write('\n')
    return os.path.relpath(path, repos.WWW)
