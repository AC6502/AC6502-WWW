"""The landing page's tour: each build's numbered points on its top still, worked out from the boards' data, never
placed by hand. Needs build123d (repos.use_venv), as tools/scene.py does, and the site's packages (npm install in
site/) for the web copies of the stills.

  make(names, preview=None)   for each build named (all five with none): every stop of tools/tours.json placed on the
                              build's top still, checked, and written into site/data/generated/tours.json with the
                              still's web copies in site/public/img/tour/; with preview, a folder, each still with its
                              points, their parts' outlines and titles drawn on it, and a contact sheet of them all.
                              Returns the faults; nothing is written when there are any.

Where a point goes. A stop names parts by board and reference (tools/tours.json says how). Each part's middle on its
board, from the board's measured data (CAD/Boards/ in its KiCad repository: the part's body), or for a board that isn't
measured from its PCB file (the middle of its pads), is taken into the build's frame by tools/scene.py, as the GLB the
still was rendered from places it, and through the still's top camera onto the picture: the camera is orthographic and
looks straight down, so a point's place on the picture is its place on the plan, its height left out. The point is the
anchor's middle, or the middle of the stop's parts when it has no anchor.

The camera is the one the still was rendered with: <BUILD>-cameras.json beside the still (tools/render_blender.py
keeps one from now on), or else work/assembly/<BUILD>/cameras.json, the camera render_blender.py reads. Either is
checked against the still itself: the camera is framed on the model's plan, so the still's opaque pixels must span
the model's box as the camera projects it, to a pixel or two.

Faults: a board, a reference or a zone the build doesn't have; a board label used twice and named without its place;
a point that lands off the machine (on a transparent pixel of the still); two points closer than tools/tours.json's
press target allows, or a point too near the picture's edge; a still that doesn't match its camera; and a still
older than the boards' measured data or the plates' data it shows (those changed in a KiCad repository since the
commit the still's sources.json records: render the still again). A still older than a board's PCB file is a note:
the picture may show old silkscreen, but no part has moved.
"""
import json, math, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repos

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, 'tours.json')))
SITE = os.path.join(repos.WWW, 'site')
OUT = os.path.join(SITE, 'data', 'generated', 'tours.json')
IMG = 'tour'                                          # under site/public/img/
FONT = os.path.join(SITE, 'public', 'fonts', 'BebasNeue-Regular.woff2')


# ---------------------------------------------------------------------------------------------------------------------
# the build's boards, by the names a tour gives them

def boards(sc):
    """{name: Board}: every board of the scene by its label, a label used twice told apart by ', left' and ', right'
    (', 1', ', 2' for more) in the scene's order, as tools/assemble.py names the GLB's nodes; and a board stacked on
    another (assemble.STACKED), over it on the same holes."""
    import assemble, scene
    out, labels, nth = {}, [q.label for q in sc.boards], {}
    for q in sc.boards:
        name = q.label
        if labels.count(q.label) > 1:
            nth[q.label] = nth.get(q.label, 0) + 1
            k = nth[q.label]
            name += f", {['left', 'right'][k - 1] if labels.count(q.label) == 2 else k}"
        out[name] = q
        if (q.repo, q.name) in assemble.STACKED:
            up, rev, gap = assemble.STACKED[(q.repo, q.name)]
            d = scene._board_data(q.repo, up, rev)
            # its PCB's frame is the lower board's (their holes are at the same places); its top face is gap + its own
            # thickness above the lower's
            out[up] = scene.Board(q.repo, up, rev, d, lambda x, y, zb, q=q, z=gap + d['thickness']: q.to(x, y, zb + z),
                                  label=up)
    return out


def _refs(spec):
    """A stop's references, 'SW1..SW67' spelt out."""
    out = []
    for r in spec:
        m = re.fullmatch(r'([A-Z]+)(\d+)\.\.([A-Z]+)(\d+)', r)
        if m and m.group(1) == m.group(3):
            out += [f'{m.group(1)}{n}' for n in range(int(m.group(2)), int(m.group(4)) + 1)]
        else:
            out.append(r)
    return out


def _part_box(p):
    """A part's box on its board (x0, y0, x1, y1, as KiCad draws it): its measured body, else its pads."""
    if p.get('body'):
        return p['body']
    if isinstance(p.get('pads'), list) and len(p['pads']) == 4:
        return p['pads']
    pts = list(p.get('pins', {}).values()) or p.get('pad_places', [])
    if not pts:
        return None
    xs, ys = zip(*pts)
    return [min(xs), min(ys), max(xs), max(ys)]


def place(entry, bds, faults, where):
    """One entry of a stop: (its middle on the plan, [its boxes on the plan as 4 corners each]), in the scene's frame
    (mm, x right, y to the back); None with a fault when it names something the build hasn't."""
    name = entry['board']
    if name not in bds:
        same = [n for n in bds if n.startswith(name + ', ')]
        faults.append(f'{where}: no board {name!r}' + (f" (it's there twice: {', '.join(same)})" if same else
                                                         f" (the build has {', '.join(bds)})"))
        return None
    q = bds[name]
    boxes = []
    if 'refs' in entry:
        for r in _refs(entry['refs']):
            p = q.parts.get(r)
            b = _part_box(p) if p else None
            if b is None:
                faults.append(f'{where}: {name} has no part {r}' if not p else f'{where}: {name} {r} has no place')
                continue
            boxes.append(b)
    elif 'zone' in entry:
        z = next((z for z in q.data.get('zones', []) if z['name'] == entry['zone']), None)
        if z is None:
            faults.append(f"{where}: {name} has no zone {entry['zone']!r}")
        else:
            boxes.append(z['box'])
    else:
        boxes.append(q.data['edge_box'])
    if not boxes:
        return None
    plan = [[q.to(x, y, 0)[:2] for x, y in ((b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3]))] for b in boxes]
    mids = [(sum(x for x, _ in c) / 4, sum(y for _, y in c) / 4) for c in plan]
    return (sum(x for x, _ in mids) / len(mids), sum(y for _, y in mids) / len(mids)), plan


# ---------------------------------------------------------------------------------------------------------------------
# the still and its camera

def camera(name):
    """(the top shot's camera, the model's box, where they came from): the still's own record, else the assembly's."""
    own = os.path.join(repos.WORK, 'stills', name, f'{name}-cameras.json')
    path = own if os.path.exists(own) else os.path.join(repos.WORK, 'assembly', name, 'cameras.json')
    c = json.load(open(path))
    return c['shots']['top'], c['bounds'], os.path.relpath(path, repos.WWW)


def projector(s):
    """scene (X, Y) mm -> the still's pixel (u, v): the orthographic top camera, glTF's frame (x right, z to the front,
    metres) with the picture's right along x and its down along z (tools/assemble.py's cameras, up = -z)."""
    W, H = s['size']
    cx, cz = s['position'][0], s['position'][2]
    hx, hy = s['half']
    if s['camera'] != 'orthographic' or abs(s['position'][1] - s['target'][1]) < 1e-9 or \
            abs(s['position'][0] - s['target'][0]) > 1e-9 or abs(s['position'][2] - s['target'][2]) > 1e-9:
        raise SystemExit("the top shot isn't an orthographic camera looking straight down")
    return lambda X, Y: (((X / 1000 - cx) / (2 * hx) + 0.5) * W, ((-Y / 1000 - cz) / (2 * hy) + 0.5) * H)


def check_still(alpha, s, bounds):
    """Faults if the still's opaque pixels don't span the model's plan box as the camera projects it."""
    import numpy as np
    W, H = s['size']
    if alpha.shape != (H, W):
        return [f'the still is {alpha.shape[1]} x {alpha.shape[0]}, its camera {W} x {H}']
    ys, xs = np.nonzero(alpha >= 250)
    seen = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    lo, hi = bounds
    p = projector(s)
    (u0, v0), (u1, v1) = p(lo[0] * 1000, -lo[2] * 1000), p(hi[0] * 1000, -hi[2] * 1000)
    want = (u0, v0, u1, v1)
    if max(abs(a - b) for a, b in zip(seen, want)) > 2.5:
        return [f'the still is not the camera\'s: the machine spans {seen} px, the camera puts it at '
                f'{tuple(round(v, 1) for v in want)}']
    return []


def stale(name):
    """(faults, notes): what changed in the KiCad repositories since the commits the still was rendered from."""
    rec = os.path.join(repos.WORK, 'stills', name, 'sources.json')
    if not os.path.exists(rec):
        return [], [f'{name}: the still has no sources.json, so its age is unknown']
    made = json.load(open(rec))['from']
    faults, notes = [], []
    for r in repos.REPOS:
        c = made.get(f'6502-{r}', {}).get('commit')
        if not c:
            continue
        for paths, out, what in ((['CAD/Boards', 'CAD/Parts'], faults, "boards' measured data or plates' data"),
                                 (['Hardware'], notes, 'PCB files')):
            changed = subprocess.run(['git', '-C', repos.repo_dir(r), 'diff', '--name-only', c, '--', *paths],
                                     capture_output=True, text=True).stdout.split()
            if changed:
                out.append(f'{name}: the still is older than 6502-{r}\'s {what} ({len(changed)} files changed since '
                           f'{c[:7]}, e.g. {changed[0]}): render it again')
    return faults, notes


# ---------------------------------------------------------------------------------------------------------------------
# a build's tour

def tour(name):
    """(the build's tour for the site, what the preview draws, faults, notes)."""
    import assemble, scene
    import numpy as np
    from PIL import Image
    spec = DATA['builds'][name]
    repo, plate, build = assemble.BUILDS[name]
    sc = scene.load(repo, plate, build)
    bds = boards(sc)
    s, bounds, cam_from = camera(name)
    p = projector(s)
    W, H = s['size']
    still = os.path.join(repos.WORK, 'stills', name, f'{name}-top.png')
    alpha = np.asarray(Image.open(still).convert('RGBA'))[..., 3]
    faults = [f'{name}: {f}' for f in check_still(alpha, s, bounds)]
    f, notes = stale(name)
    faults += f
    notes.append(f'{name}: camera from {cam_from}')
    stops, drawn = [], []
    for i, st in enumerate(spec['stops'], 1):
        where = f"{name} stop {i} ({st['title']})"
        parts = [place(e, bds, faults, where) for e in st['parts']]
        anchor = place(st['anchor'], bds, faults, where + ', anchor') if 'anchor' in st else None
        if any(x is None for x in parts) or ('anchor' in st and anchor is None):
            continue
        X, Y = anchor[0] if anchor else (sum(m[0] for m, _ in parts) / len(parts), sum(m[1] for m, _ in parts) / len(parts))
        u, v = p(X, Y)
        if not (0 <= u < W and 0 <= v < H) or alpha[int(v), int(u)] < 250:
            faults.append(f'{where}: its point ({u:.0f}, {v:.0f}) px lands off the machine')
        stops.append({'title': st['title'], 'text': st['text'], 'x': round(u / W * 100, 2), 'y': round(v / H * 100, 2),
                      'closeup': {'file': '', 'alt': '', 'placeholder': 'Close-up render of this stop'}})
        drawn.append({'n': i, 'title': st['title'], 'u': u, 'v': v,
                      'boxes': [[p(*c) for c in box] for _, plan in parts for box in plan]})
    # the press targets, at the width the page shows the picture
    pr = DATA['press']
    k = pr['width'] / W
    need = pr['target'] + pr['gap']
    for a in range(len(drawn)):
        A = drawn[a]
        if min(A['u'] * k, (W - A['u']) * k, A['v'] * k, (H - A['v']) * k) < pr['target'] / 2:
            faults.append(f"{name} stop {A['n']} ({A['title']}): within half a point of the picture's edge")
        for B in drawn[a + 1:]:
            d = math.hypot(A['u'] - B['u'], A['v'] - B['v']) * k
            if d < need:
                faults.append(f"{name} stops {A['n']} ({A['title']}) and {B['n']} ({B['title']}): {d:.0f} px apart "
                              f"at {pr['width']} px wide, {need} needed")
    return {'stops': stops}, {'still': still, 'size': (W, H), 'stops': drawn}, faults, notes


def web_image(name, id_, alt):
    """The still's web copies, by the site's own image script: its picture entry."""
    im = DATA['image']
    cmd = ['node', os.path.join(SITE, 'scripts', 'images.mjs'), os.path.join(repos.WORK, 'stills', name, f'{name}-top.png'),
           f'{IMG}/{id_}', ','.join(str(w) for w in im['widths']), '--background', im['background']]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=SITE)
    if r.returncode:
        raise SystemExit(f'{name}: site/scripts/images.mjs failed (npm install in site/?)\n{r.stderr}')
    sys.stderr.write(r.stderr)
    return dict(json.loads(r.stdout), alt=alt)


# ---------------------------------------------------------------------------------------------------------------------
# previews, to check the points by eye

def _font(size):
    from PIL import ImageFont
    for f in (FONT, '/System/Library/Fonts/Helvetica.ttc'):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def preview(name, d, folder):
    """The still on the tour's background, each stop's parts outlined, its point as the page draws it (the press
    target's size at the page's width) with its number, and under the picture the stops' titles."""
    from PIL import Image, ImageDraw
    W, H = d['size']
    r = DATA['press']['target'] / 2 * W / DATA['press']['width']
    big, small = _font(int(r * 1.1)), _font(int(r * 0.75))
    line = int(r * 1.1)
    rows = math.ceil(len(d['stops']) / 2)
    img = Image.new('RGBA', (W, H + rows * line + 40), DATA['image']['background'])
    img.alpha_composite(Image.open(d['still']).convert('RGBA'))
    dr = ImageDraw.Draw(img)
    for s in d['stops']:
        for box in s['boxes']:
            dr.line(box + box[:1], fill=(255, 200, 0, 255), width=3)
    for i, s in enumerate(d['stops']):
        u, v = s['u'], s['v']
        dr.ellipse((u - r, v - r, u + r, v + r), fill=(10, 10, 10, 255), outline=(255, 255, 255, 255), width=6)
        dr.text((u, v + r * 0.05), str(s['n']), font=big, fill='white', anchor='mm')
        dr.text((60 + (i % 2) * W / 2, H + 20 + (i // 2) * line), f"{s['n']}  {s['title']}", font=small, fill='white',
                anchor='lt')
    dr.text((30, 30), name, font=big, fill='white', anchor='lt')
    out = os.path.join(folder, f'{name}-tour.png')
    img.convert('RGB').save(out)
    return out


def contact_sheet(paths, folder):
    from PIL import Image
    w = 1200
    tiles = [Image.open(p).convert('RGB') for p in paths]
    tiles = [t.resize((w, round(t.height * w / t.width))) for t in tiles]
    cols = 2 if len(tiles) > 1 else 1
    rows = math.ceil(len(tiles) / cols)
    h = max(t.height for t in tiles)
    sheet = Image.new('RGB', (w * cols, h * rows), DATA['image']['background'])
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * w, (i // cols) * h))
    out = os.path.join(folder, 'contact-sheet.png')
    sheet.save(out)
    return out


# ---------------------------------------------------------------------------------------------------------------------

def make(names=None, preview_dir=None):
    names = names or list(DATA['builds'])
    faults, notes, done, shown = [], [], {}, []
    for name in names:
        if name not in DATA['builds']:
            raise SystemExit(f"No tour for {name!r}: {', '.join(DATA['builds'])}")
        t, d, f, n = tour(name)
        faults += f
        notes += n
        done[name] = (t, d)
    for n in notes:
        print('NOTE', n)
    if faults:
        return faults
    out = json.load(open(OUT)) if os.path.exists(OUT) else {}
    out['_about'] = ('Written by tools/build.py tours from tools/tours.json, the tour\'s one source: edit that and run '
                     'the tool again, never this file. Each build\'s tour picture and its stops, each point placed from '
                     'the boards\' data on the picture, in percent across and down it. _sources: the commits it was '
                     'made from.')
    for name, (t, d) in done.items():
        spec = DATA['builds'][name]
        out[spec['id']] = {'image': web_image(name, spec['id'], spec['alt']), 'stops': t['stops'],
                           '_sources': repos.sources()}
        if preview_dir:
            os.makedirs(preview_dir, exist_ok=True)
            shown.append(preview(name, d, preview_dir))
        print(f"{name}: {len(t['stops'])} stops, " + '; '.join(f"{s['title']} ({s['x']}, {s['y']})" for s in t['stops']))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write('\n')
    print(OUT)
    if len(shown) > 1:
        shown.append(contact_sheet(shown, preview_dir))
    for s in shown:
        print(s)
    return []
