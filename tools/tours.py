"""The landing page's tour: each build's numbered points on its top still, worked out from the boards' data, never
placed by hand. Needs build123d (repos.use_venv), as tools/scene.py does, and the site's packages (npm install in
site/) for the web copies of the stills.

  make(names, preview=None)   for each build named (all five with none): every stop of tools/tours.json placed on the
                              build's top still, checked, and written into site/data/generated/tours.json with the
                              still's web copies in site/public/img/tour/; with preview, a folder, each still with its
                              points, their parts' outlines and titles drawn on it, and a contact sheet of them all,
                              and for a build with close-ups a contact sheet of those, each with its stop's number and
                              title. Returns the faults; nothing is written when there are any.
  write_closeup_cameras(name, option=None, folder=None)
                              work/closeups/<BUILD>/cameras.json, each stop's close-up camera (below), which
                              tools/build.py closeups writes and renders; with option, a trial of that option of each
                              stop that gives it, into folder. Returns (its path, the shots, faults).
  closeups_due(name, shots)   which of those shots to render: each with no picture yet, or one rendered through
                              another camera or at another size; all of them when the close-ups are older than the
                              boards' data.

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

The close-ups. Pressing a point opens its stop's panel with a close-up of its parts, and its camera is worked out the
same way as the point: each part's box on its board (its measured body, as above), from the board's underside up to
the part's measured height (a part under the board, down to its height below), taken into the build's frame by
tools/scene.py. A stop of a whole board or a zone takes the board's or the zone's box, up to its tallest part. Every
close-up is seen through the one lens tools/cameras.json's closeup shot gives, and from its one direction unless the
stop's closeup gives its own (below), and framed on the corners of its stop's boxes by tools/assemble.py's frame, as
the stills are framed on the build's, so each stop's parts fill the same share of their picture, centered, however far
they spread. tools/build.py closeups renders them
with tools/render_blender.py into work/closeups/<BUILD>/, as <BUILD>-<stop>.png, the stop's title in lower case with
hyphens for its name. A stop's close-up goes into the site when its picture is there, with its alt from tools/tours.json
(its closeup's alt); until then the panel shows a placeholder.

A close-up is framed on the stop's own parts unless the stop's closeup names parts of its own, in the same form: the
stop's point and the parts it outlines stay as they are, and only the close-up's camera is framed on the closeup's
parts. That is for a stop whose parts spread too far for a close-up, as a keyboard of 67 keys across the whole board
does: its close-up is framed on a few keys instead.

A stop's closeup may also give its own azimuth and elevation, in tools/cameras.json's terms, in place of the closeup
shot's direction; the lens, the size and the share of the frame stay the shot's, and the framing on the parts is the
same. That is for a card standing in a slot: its parts face one side, and the camera must look at that face. The
COB's cards face east, to the right, so the shot's direction from the front left sees only their backs.

A card's chips can still be hidden by the card in front of it, 16.5 mm away in the next slot. A stop's closeup may
give options, other close-ups of the stop, and name the one it uses (option); each is rendered from a variant of the
build made for it (tools/scene.py's _varied, kept by tools/assemble.py's variant_glb), and only its close-up: the
stop's point and the stills stay the build's own. An option's lift (mm) raises each card it is framed on out of its
slot, and its alone leaves out every other card in the same Backplanes. lift_needed works out how far a card must
rise for every part on its face to clear the cards in front of it, seen from its close-up's direction, and a lift
short of that is a fault. Every option's camera is checked against the softboxes, used or not, so whichever is picked
is ready, and the variant is part of the close-up's camera: changing the option makes the close-up out of date.

The clear tops mirror the studio. Every close-up camera, rendered or not, is checked against tools/look.json's
softboxes as they would be seen mirrored in a clear top (mirror_margin): rays through a grid across its whole frame,
reflected off a horizontal plane, must all miss every softbox, as tools/assemble.py's studio_hdr draws it. A box seen
mirrored veils the black board under the top gray. Each close-up's margin, the angle by which its view misses
the nearest softbox, is a note.

Faults: a board, a reference or a zone the build doesn't have; a board label used twice and named without its place;
a point that lands off the machine (on a transparent pixel of the still); two points closer than tools/tours.json's
press target allows, or a point too near the picture's edge; a still that doesn't match its camera; and a still
older than the boards' measured data or the plates' data it shows (those changed in a KiCad repository since the
commit the still's sources.json records: render the still again). A still older than a board's PCB file is a note:
the picture may show old silkscreen, but no part has moved. A close-up is checked the same way, and faults when its
stop has no alt for it, when it was rendered through a camera other than the one its stop's parts give now (a part
moved, the parts its close-up is framed on changed, its closeup's own direction or option changed, or
tools/cameras.json's closeup changed), when it isn't the camera's size (a quick look rendered smaller), and when it is older than the
boards' measured data or the plates' data. A close-up camera whose mirrored view falls inside a softbox is a fault
whether its picture is rendered yet or not. Two stops of a build
with the same title are a fault, since their close-ups would share a name. A build with no close-ups yet is a note.
"""
import json, math, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repos

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, 'tours.json')))
SITE = os.path.join(repos.WWW, 'site')
OUT = os.path.join(SITE, 'data', 'generated', 'tours.json')
IMG = 'tour'                                          # under site/public/img/
CLOSEUPS = os.path.join(repos.WORK, 'closeups')
FONT = os.path.join(SITE, 'public', 'fonts', 'BebasNeue-Regular.woff2')


# ---------------------------------------------------------------------------------------------------------------------
# the build's boards, by the names a tour gives them

def boards(sc):
    """{name: Board}: every board of the scene by its label, a label used twice told apart by ', left' and ', right'
    (', 1', ', 2' for more) in the scene's order, as tools/assemble.py names the GLB's nodes; and a board stacked on
    another (assemble.STACKED), over it on the same holes."""
    import assemble, scene
    out, labels, nth = {}, [q.label for q in sc.boards], {}
    # a switch with a printed part on it, through the top: the part's top, up from the board's top face, mm
    for p in sc.top_printed()[0]:
        q = p['top_at'][0]
        top = p['solid'].bounding_box().max.Z - q.z_top
        q.pressed = dict(getattr(q, 'pressed', {}), **{r: max(top, getattr(q, 'pressed', {}).get(r, 0.0)) for r in p['refs']})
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
    """A stop's references, 'SW1..SW67' spelled out."""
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


def _heights(q, parts):
    """(lowest, highest) on a board, up from its top face, mm: its underside, up to its tallest part on top and down to
    its tallest part underneath (side B). A switch pressed through the top by a printed part reaches the printed part's
    top (boards' pressed), so a close-up of the switch shows what a finger presses. A board read from its PCB file has
    no heights, so only its thickness counts."""
    lo, hi = -q.thickness, 0.0
    pressed = getattr(q, 'pressed', {})
    for p in parts:
        h = max(p.get('height') or 0.0, pressed.get(p.get('ref'), 0.0) if p.get('side') != 'B' else 0.0)
        if p.get('side') == 'B':
            lo = min(lo, -q.thickness - h)
        else:
            hi = max(hi, h)
    return lo, hi


def _inside(p, box):
    b = _part_box(p)
    return b is not None and box[0] <= (b[0] + b[2]) / 2 <= box[2] and box[1] <= (b[1] + b[3]) / 2 <= box[3]


def place(entry, bds, faults, where):
    """One entry of a stop: (its middle on the plan, [its boxes on the plan as 4 corners each], [its boxes in 3D as 8
    corners each, in glTF's frame, meters]), the first two in the scene's frame (mm, x right, y to the back); None with
    a fault when it names something the build hasn't."""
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
            boxes.append((b, [p]))
    elif 'zone' in entry:
        z = next((z for z in q.data.get('zones', []) if z['name'] == entry['zone']), None)
        if z is None:
            faults.append(f"{where}: {name} has no zone {entry['zone']!r}")
        else:
            boxes.append((z['box'], [p for p in q.data['parts'] if _inside(p, z['box'])]))
    else:
        boxes.append((q.data['edge_box'], q.data['parts']))
    if not boxes:
        return None
    plan = [[q.to(x, y, 0)[:2] for x, y in ((b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3]))] for b, _ in boxes]
    mids = [(sum(x for x, _ in c) / 4, sum(y for _, y in c) / 4) for c in plan]
    solids = []
    for b, ps in boxes:
        z0, z1 = _heights(q, ps)
        solids.append([(X / 1000, Z / 1000, -Y / 1000) for X, Y, Z in
                       (q.to(x, y, z) for x in (b[0], b[2]) for y in (b[1], b[3]) for z in (z0, z1))])
    return (sum(x for x, _ in mids) / len(mids), sum(y for _, y in mids) / len(mids)), plan, solids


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
    meters) with the picture's right along x and its down along z (tools/assemble.py's cameras, up = -z)."""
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


def stale(name, kind='stills', what='the still', again='render it again'):
    """(faults, notes): what changed in the KiCad repositories since the commits the still (or the close-ups, kind
    'closeups') were rendered from. A deleted file isn't counted: a board retired from a repo is in no build, and a
    build that used one would no longer assemble."""
    rec = os.path.join(repos.WORK, kind, name, 'sources.json')
    plural = what.endswith('s')
    if not os.path.exists(rec):
        return [], [f"{name}: {what} {'have' if plural else 'has'} no sources.json, so {'their' if plural else 'its'} "
                    f"age is unknown"]
    made = json.load(open(rec))['from']
    faults, notes = [], []
    for r in repos.REPOS:
        c = made.get(f'AC6502-{r}', {}).get('commit')
        if not c:
            continue
        what_ = what + (' are' if plural else ' is')
        for paths, out, data in ((['CAD/Boards', 'CAD/Parts'], faults, "boards' measured data or plates' data"),
                                 (['Hardware'], notes, 'PCB files')):
            changed = subprocess.run(['git', '-C', repos.repo_dir(r), 'diff', '--name-only', '--diff-filter=d', c, '--', *paths],
                                     capture_output=True, text=True).stdout.splitlines()
            if changed:
                out.append(f'{name}: {what_} older than AC6502-{r}\'s {data} ({len(changed)} files changed since '
                           f'{c[:7]}, e.g. {changed[0]}): {again}')
    return faults, notes


# ---------------------------------------------------------------------------------------------------------------------
# a build's tour

def slug(title):
    """A stop's name for its close-up's files: its title in lower case, words joined by hyphens."""
    return re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')


def closeup_spec(st, option=None):
    """A stop's closeup as it is used: its own keys, or with the option it names ('option', one of its 'options') put
    over them; option, when given, names the one to use instead (a trial of an option the stop doesn't use yet), and a
    stop without that option keeps its own. An option's close-up is another picture, so its parts and its alt are the
    option's own, or none (framed on the stop's parts; no alt until it's rendered and looked at); its azimuth and
    elevation are the closeup's unless it gives its own. 'options' and 'option' themselves are left out."""
    c = st.get('closeup', {})
    use = option if option and option in c.get('options', {}) else c.get('option')
    out = {k: v for k, v in c.items() if k not in ('options', 'option')}
    if use:
        if use not in c.get('options', {}):
            raise SystemExit(f"tools/tours.json: {st['title']}'s closeup uses option {use!r}, which it doesn't give")
        out = {k: v for k, v in out.items() if k not in ('parts', 'alt')}
        out.update(c['options'][use])
        out['_option'] = use
    return out


def _slot_cards(name):
    """{label: (the board it stands in, which of that name)} of every card scene.json stands in a slot in the build."""
    import assemble, scene
    repo, _, build = assemble.BUILDS[name]
    return {e.get('label') or e['board']: (e['place']['board'], e['place'].get('n', 1))
            for e in scene.DATA['builds'].get(f'{repo}|{build}', {}).get('boards', []) if e['place']['how'] == 'slot'}


def variant_of(name, st, spec):
    """The variant of the build (tools/scene.py's _varied) a stop's close-up is rendered from, or None: its closeup's
    'lift' (mm) raises each card the close-up is framed on that far out of its slot; its 'alone' leaves out every other
    card standing in the same Backplanes, so nothing stands between the camera and the card's face."""
    if not spec.get('lift') and not spec.get('alone'):
        return None
    cards = _slot_cards(name)
    mine = [e['board'] for e in (spec.get('parts') or st['parts']) if e['board'] in cards]
    if not mine:
        raise SystemExit(f"tools/tours.json: {st['title']}'s close-up lifts or leaves alone a card, but names none")
    v = {}
    if spec.get('lift'):
        v['lift'] = {c: spec['lift'] for c in mine}
    if spec.get('alone'):
        hosts = {cards[c] for c in mine}
        v['leave_out'] = sorted(c for c, h in cards.items() if h in hosts and c not in mine)
    return v


def lift_needed(name, st, option):
    """How far a stop's cards must be lifted (mm) for every part on their faces to clear, seen from its close-up's
    direction, the top edge of each other card standing between them and the camera; the edge's own fingers, which
    stay behind the card in front, aside. A part's box is taken on the card's face (its parts' heights aren't measured
    on a card read from its PCB file), and a ray from each corner towards the camera must pass over every other card's
    back face. The stop's own cards are lifted together, so they aren't counted as each other's blockers."""
    import assemble, scene
    repo, plate, build = assemble.BUILDS[name]
    spec = closeup_spec(st, option)
    shot = closeup_shot(st, option)
    a, e = math.radians(shot['azimuth']), math.radians(shot['elevation'])
    v = (math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e))    # towards the camera, the scene's frame
    cards = _slot_cards(name)
    bds = boards(scene.load(repo, plate, build))
    mine = [c['board'] for c in (spec.get('parts') or st['parts']) if c['board'] in cards]
    walls = []
    for c in cards:
        if c in mine:
            continue
        q = bds[c]
        n = q.vec(0, 0, 1)                                   # the card's front, the way its parts face
        pts = [q.to(x, y, -q.thickness) for x, y in q.data['outlines'][0]]
        walls.append((n, pts[0], pts + [q.to(x, y, 0) for x, y in q.data['outlines'][0]]))
    need = 0.0
    for c in mine:
        q = bds[c]
        edge = q.data['edge_box'][3]
        for p in q.data['parts']:
            b = _part_box(p)
            if b is None or b[3] > edge - 8:                 # the card edge's fingers
                continue
            for P in (q.to(x, y, 0) for x in (b[0], b[2]) for y in (b[1], b[3])):
                for n, back, outline in walls:
                    dv = sum(i * j for i, j in zip(n, v))
                    if abs(dv) < 1e-9:
                        continue
                    t = sum(i * (j - k) for i, j, k in zip(n, back, P)) / dv
                    if t <= 0:
                        continue
                    hit = [P[i] + t * v[i] for i in range(3)]
                    # inside the card's box (both its faces), up to its top, which is what the lift must clear
                    if not all(min(o[i] for o in outline) - 1e-6 <= hit[i] <= max(o[i] for o in outline) + 1e-6
                               for i in (0, 1)):
                        continue
                    need = max(need, max(o[2] for o in outline) - hit[2])
    return need


def placed_stops(name, faults, option=None):
    """Each stop of the build's tour with its parts, its anchor and its close-up's own parts placed (place above):
    (parts, anchor or None, close-up parts or None, the close-up's variant or None), or None for a stop that names
    something the build hasn't, with its fault. The stop's point and parts are placed in the build as its stills
    show it; the close-up's parts in the variant its closeup asks for (variant_of), where a lifted card's parts are
    higher. option: an option to use in place of each stop's own (closeup_spec)."""
    import assemble, scene
    repo, plate, build = assemble.BUILDS[name]
    bds = boards(scene.load(repo, plate, build))
    varied = {}
    out, titles = [], [st['title'] for st in DATA['builds'][name]['stops']]
    for i, st in enumerate(DATA['builds'][name]['stops'], 1):
        where = f"{name} stop {i} ({st['title']})"
        if [slug(t) for t in titles].count(slug(st['title'])) > 1:
            faults.append(f'{where}: another stop has the same title, so their close-ups would share a name')
        parts = [place(e, bds, faults, where) for e in st['parts']]
        anchor = place(st['anchor'], bds, faults, where + ', anchor') if 'anchor' in st else None
        spec = closeup_spec(st, option)
        v = variant_of(name, st, spec)
        on = bds
        if v:
            key = json.dumps(v, sort_keys=True)
            if key not in varied:
                varied[key] = boards(scene.load(repo, plate, build, v))
            on = varied[key]
        own = spec.get('parts') or (st['parts'] if v else None)
        framed = [place(e, on, faults, where + ', close-up') for e in own] if own else None
        bad = any(x is None for x in parts + (framed or [])) or ('anchor' in st and anchor is None)
        out.append(None if bad else (parts, anchor, framed, v))
    return out


def closeup_shot(st, option=None):
    """tools/cameras.json's closeup shot for a stop: its direction the stop's closeup's own azimuth and elevation where
    it gives them (a card whose parts face away from the shot's own direction), the rest the shot's."""
    import assemble
    own = closeup_spec(st, option)
    return dict(assemble.CAMERAS['shots']['closeup'], **{k: own[k] for k in ('azimuth', 'elevation') if k in own})


def closeup_cameras(name, placed, option=None):
    """{the stop's slug: its close-up camera}: the stop's closeup shot (closeup_shot) framed on the corners of the boxes
    of the stop's close-up parts, or of its own parts when its closeup names none, in glTF's frame (tools/assemble.py's
    frame). A close-up rendered from a variant of the build carries it as the camera's 'variant', so a changed option
    makes the close-up out of date as a moved camera does."""
    import assemble
    out = {}
    for st, x in zip(DATA['builds'][name]['stops'], placed):
        if x is not None:
            framed = x[2] or x[0]
            cam = assemble.frame([c for _, _, solids in framed for box in solids for c in box], closeup_shot(st, option))
            if x[3]:
                cam['variant'] = x[3]
            out[slug(st['title'])] = cam
    return out


def mirror_margin(cam, n=33):
    """How far a camera's view mirrored in a clear top stays from the studio's softboxes (tools/look.json): rays through
    an n by n grid across its frame, corners, edges and middle, reflected off a horizontal plane (the tops are flat),
    each against each softbox as tools/assemble.py's studio_hdr draws it, a rectangle on the plane that touches the sky
    at the box's center, its half size an angle each way from there. A ray's margin is the angle by which it misses the
    box, along the box's width or its height, whichever is more; negative inside it. The whole frame is sampled, not
    only its corners: the back box's lower edge, seen mirrored, bows into the middle of the frame's far edge before it
    reaches a corner. (the least margin in degrees, the softbox's name)."""
    import assemble
    import numpy as np
    pos, target = np.array(cam['position'], float), np.array(cam['target'], float)
    f = (target - pos) / np.linalg.norm(target - pos)
    r = np.cross(f, cam.get('up', [0, 1, 0]))
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    W, H = cam['size']
    ty = math.tan(math.radians(cam['fov']) / 2)
    tx = ty * W / H
    g = np.linspace(-1, 1, n)
    X, Y = np.meshgrid(g, g)
    d = f + X[..., None] * tx * r + Y[..., None] * ty * u
    d = (d / np.linalg.norm(d, axis=-1, keepdims=True)).reshape(-1, 3) * [1, -1, 1]
    best = (math.inf, None)
    for b in assemble.LOOK['light']['softboxes']:
        az, al = math.radians(b['azimuth']), math.radians(b['elevation'])
        c = np.array([math.cos(al) * math.sin(az), math.sin(al), math.cos(al) * math.cos(az)])
        right = np.array([math.cos(az), 0, -math.sin(az)])
        up = np.cross(c, right)
        z = d @ c
        front = z > 1e-9
        if not front.any():
            continue
        ax = np.degrees(np.arctan(np.abs(d[front] @ right) / z[front])) - b['size'][0] / 2
        ay = np.degrees(np.arctan(np.abs(d[front] @ up) / z[front])) - b['size'][1] / 2
        m = float(np.maximum(ax, ay).min())
        if m < best[0]:
            best = (m, b['name'])
    return best


def write_closeup_cameras(name, option=None, folder=None):
    """work/closeups/<name>/cameras.json (or folder's): the close-ups' cameras, in the form tools/render_blender.py
    reads (the table's height from the build's own cameras.json, for the shadow catcher); with option, each stop that
    gives that option uses it (a trial). (its path, the shots' names, faults)."""
    if name not in DATA['builds']:
        raise SystemExit(f"No tour for {name!r}: {', '.join(DATA['builds'])}")
    faults = []
    shots = closeup_cameras(name, placed_stops(name, faults, option), option)
    if faults:
        return None, [], faults
    table = json.load(open(os.path.join(repos.WORK, 'assembly', name, 'cameras.json')))['table']
    folder = folder or os.path.join(CLOSEUPS, name)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'cameras.json')
    with open(path, 'w') as f:
        json.dump({'table': table, 'shots': shots}, f, indent=1)
    return path, list(shots), []


def closeups_due(name, shots):
    """The shots of write_closeup_cameras that need rendering (see the docstring above), and why, as {shot: reason}."""
    from PIL import Image
    folder = os.path.join(CLOSEUPS, name)
    want = json.load(open(os.path.join(folder, 'cameras.json')))['shots']
    rec = os.path.join(folder, f'{name}-cameras.json')
    made = json.load(open(rec))['shots'] if os.path.exists(rec) else {}
    old, _ = stale(name, 'closeups', 'the close-ups')
    due = {}
    for k in shots:
        png = os.path.join(folder, f'{name}-{k}.png')
        if not os.path.exists(png):
            due[k] = 'no picture yet'
        elif old:
            due[k] = 'older than the boards\' data'
        elif not _same_camera(made.get(k), want[k]):
            due[k] = 'its camera changed'
        elif Image.open(png).size != tuple(want[k]['size']):
            due[k] = 'not full size'
    return due


def _same_camera(a, b):
    """Whether a close-up was rendered through camera b: its place, aim, lens and size, and the variant of the build it
    was rendered from (a card lifted, or its neighbors left out), which a camera alone doesn't show."""
    return bool(a) and a['size'] == b['size'] and a['fov'] == b['fov'] and a.get('variant') == b.get('variant') and \
        max(abs(x - y) for k in ('position', 'target') for x, y in zip(a[k], b[k])) < 1e-6


def tour(name):
    """(the build's tour for the site, what the preview draws, faults, notes)."""
    import numpy as np
    from PIL import Image
    spec = DATA['builds'][name]
    s, bounds, cam_from = camera(name)
    p = projector(s)
    W, H = s['size']
    still = os.path.join(repos.WORK, 'stills', name, f'{name}-top.png')
    alpha = np.asarray(Image.open(still).convert('RGBA'))[..., 3]
    faults = [f'{name}: {f}' for f in check_still(alpha, s, bounds)]
    f, notes = stale(name)
    faults += f
    notes.append(f'{name}: camera from {cam_from}')
    placed = placed_stops(name, faults)
    # the close-ups: those rendered, each checked against the camera its stop's parts give now
    folder = os.path.join(CLOSEUPS, name)
    want = closeup_cameras(name, placed)
    # every close-up camera, rendered or not: what it sees mirrored in a clear top must miss the softboxes
    margins = {k: mirror_margin(c) for k, c in want.items()}
    for k, (m, box) in margins.items():
        if m < 0:
            faults.append(f'{name} close-up {k}: its view mirrored in the clear top falls {-m:.1f}° inside the {box} '
                          f'softbox (tools/look.json): give its closeup another azimuth or elevation')
    if margins:
        notes.append(f'{name}: close-ups mirrored in the clear top miss the softboxes by ' + ', '.join(
            f'{m:.1f}° ({k}, {box})' for k, (m, box) in margins.items()))
    # the options a stop's closeup gives but doesn't use yet are checked too, so whichever is picked is ready
    for opt in sorted({o for st in spec['stops'] for o in st.get('closeup', {}).get('options', {})}):
        have = [slug(st['title']) for st in spec['stops'] if opt in st.get('closeup', {}).get('options', {})]
        cams = closeup_cameras(name, placed_stops(name, faults, opt), opt)
        m_ = {k: mirror_margin(cams[k]) for k in have if k in cams}
        for k, (m, box) in m_.items():
            if m < 0:
                faults.append(f'{name} close-up {k}, option {opt}: its view mirrored in the clear top falls {-m:.1f}° '
                              f'inside the {box} softbox (tools/look.json): give the option another azimuth or elevation')
        notes.append(f'{name}: option {opt}\'s close-ups mirrored in the clear top miss the softboxes by ' + ', '.join(
            f'{m:.1f}° ({k}, {box})' for k, (m, box) in m_.items()))
    # a lifted card must clear the cards in front of it, from its close-up's direction, whether the option is used yet
    # or not
    for st in spec['stops']:
        for opt in [None] + sorted(st.get('closeup', {}).get('options', {})):
            c = closeup_spec(st, opt)
            if opt and c.get('_option') != opt or not c.get('lift'):
                continue
            need = lift_needed(name, st, opt)
            what = f"{name} close-up {slug(st['title'])}" + (f', option {opt}' if opt else '')
            if c['lift'] + 1e-6 < need:
                faults.append(f"{what}: lifted {c['lift']:g} mm, but its parts clear the cards in front of it only from "
                              f"{need:.1f} mm, seen from its direction")
            else:
                notes.append(f"{what}: lifted {c['lift']:g} mm, {need:.1f} needed")
    rec = os.path.join(folder, f'{name}-cameras.json')
    made = json.load(open(rec))['shots'] if os.path.exists(rec) else {}
    if any(os.path.exists(os.path.join(folder, f'{name}-{k}.png')) for k in want):
        f, n = stale(name, 'closeups', 'the close-ups', f'python3 tools/build.py closeups {name}')
        faults += f
        notes += n
    stops, drawn, closeups, missing = [], [], [], []
    for i, (st, x) in enumerate(zip(spec['stops'], placed), 1):
        if x is None:
            continue
        where = f"{name} stop {i} ({st['title']})"
        parts, anchor, _, _ = x
        X, Y = anchor[0] if anchor else (sum(m[0] for m, _, _ in parts) / len(parts), sum(m[1] for m, _, _ in parts) / len(parts))
        u, v = p(X, Y)
        if not (0 <= u < W and 0 <= v < H) or alpha[int(v), int(u)] < 250:
            faults.append(f'{where}: its point ({u:.0f}, {v:.0f}) px lands off the machine')
        stops.append({'title': st['title'], 'text': st['text'], 'x': round(u / W * 100, 2), 'y': round(v / H * 100, 2),
                      'closeup': {'file': '', 'alt': '', 'placeholder': 'Close-up render of this stop'}})
        drawn.append({'n': i, 'title': st['title'], 'u': u, 'v': v,
                      'boxes': [[p(*c) for c in box] for _, plan, _ in parts for box in plan]})
        k = slug(st['title'])
        png = os.path.join(folder, f'{name}-{k}.png')
        if not os.path.exists(png):
            missing.append(st['title'])
            continue
        alt = closeup_spec(st).get('alt')
        if not alt:
            faults.append(f'{where}: it has a close-up, {os.path.relpath(png, repos.WWW)}, but no closeup alt in '
                          f'tools/tours.json' + (f" for its option {closeup_spec(st)['_option']}"
                                                 if '_option' in closeup_spec(st) else ''))
        if not _same_camera(made.get(k), want[k]):
            faults.append(f'{where}: its close-up was rendered through another camera than its parts give now (they '
                          f'moved, the parts it is framed on changed, its closeup\'s own direction or option changed, '
                          f'or tools/cameras.json\'s closeup changed): '
                          f'python3 tools/build.py closeups {name}')
        elif Image.open(png).size != tuple(want[k]['size']):
            faults.append(f"{where}: its close-up is {Image.open(png).size}, its camera {tuple(want[k]['size'])}: a "
                          f"quick look, not the close-up")
        closeups.append({'n': i, 'title': st['title'], 'index': len(stops) - 1, 'png': png, 'slug': k, 'alt': alt})
    if missing and not closeups:
        notes.append(f'{name}: no close-ups yet (python3 tools/build.py closeups {name})')
    elif missing:
        notes.append(f"{name}: no close-up yet of {', '.join(missing)} (python3 tools/build.py closeups {name})")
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
    return {'stops': stops}, {'still': still, 'size': (W, H), 'stops': drawn, 'closeups': closeups}, faults, notes


def web_image(src, name, widths, alt):
    """A picture's web copies, by the site's own image script, filled with the tour's background where the render is
    transparent: its picture entry."""
    cmd = ['node', os.path.join(SITE, 'scripts', 'images.mjs'), src, f'{IMG}/{name}', ','.join(str(w) for w in widths),
           '--background', DATA['image']['background']]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=SITE)
    if r.returncode:
        raise SystemExit(f'{src}: site/scripts/images.mjs failed (npm install in site/?)\n{r.stderr}')
    sys.stderr.write(r.stderr)
    return dict(json.loads(r.stdout), alt=alt)


def machine_box(still, stops, margin=0.01, room=0.03):
    """The machine's box on its still, [left, top, right, bottom] as fractions of its width and height: its opaque
    pixels and margin more on each side, grown where a stop's point is nearer its edge than room (half a point's
    circle on a phone), within the still. On a phone the tour shows the still cropped to it
    (site/app/components/TourSection.vue), so the points are further apart."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(still).getchannel('A'))
    ys, xs = np.nonzero(a >= 250)
    H, W = a.shape
    b = [xs.min() / W - margin, ys.min() / H - margin, (xs.max() + 1) / W + margin, (ys.max() + 1) / H + margin]
    for s in stops:
        x, y = s['x'] / 100, s['y'] / 100
        b = [min(b[0], x - room), min(b[1], y - room * W / H), max(b[2], x + room), max(b[3], y + room * W / H)]
    return [round(min(max(v, 0.0), 1.0), 4) for v in b]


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


def closeup_sheet(name, d, folder):
    """The build's close-ups side by side on the tour's background, three across, each with its stop's number and title
    under it, at half their size."""
    from PIL import Image, ImageDraw
    tiles = [(c, Image.open(c['png']).convert('RGBA')) for c in d['closeups']]
    w = tiles[0][1].width // 2
    h = max(round(t.height * w / t.width) for _, t in tiles)
    font, line, pad = _font(44), 70, 20
    cols = min(3, len(tiles))
    rows = math.ceil(len(tiles) / cols)
    sheet = Image.new('RGBA', (cols * (w + pad) + pad, rows * (h + line + pad) + pad + line), DATA['image']['background'])
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, pad), f'{name}: close-ups', font=font, fill='white', anchor='lt')
    for i, (c, t) in enumerate(tiles):
        x, y = pad + (i % cols) * (w + pad), pad + line + (i // cols) * (h + line + pad)
        sheet.alpha_composite(t.resize((w, round(t.height * w / t.width)), Image.LANCZOS), (x, y))
        dr.text((x, y + h + 12), f"{c['n']}  {c['title']}", font=font, fill='white', anchor='lt')
    out = os.path.join(folder, f'{name}-closeups.png')
    sheet.convert('RGB').save(out)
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
    faults, notes, done, shown, sheets = [], [], {}, [], []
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
                     'the boards\' data on the picture, in percent across and down it, and its close-up once '
                     'tools/build.py closeups has rendered it. _sources: the commits it was made from.')
    for name, (t, d) in done.items():
        spec = DATA['builds'][name]
        im = DATA['image']
        still = os.path.join(repos.WORK, 'stills', name, f'{name}-top.png')
        out[spec['id']] = {'image': web_image(still, spec['id'], im['widths'], spec['alt']), 'box': machine_box(still, t['stops']),
                           'stops': t['stops'], '_sources': repos.sources()}
        for c in d['closeups']:
            t['stops'][c['index']]['closeup'] = web_image(c['png'], f"{spec['id']}-{c['slug']}",
                                                          DATA['closeup']['widths'], c['alt'])
        # a close-up's web copies that no stop shows now (a stop renamed or taken out)
        kept = {f"{spec['id']}-{c['slug']}" for c in d['closeups']}
        folder = os.path.join(SITE, 'public', 'img', IMG)
        for f in os.listdir(folder):
            m = re.fullmatch(rf"({re.escape(spec['id'])}-[a-z0-9-]+)-\d+\.webp", f)
            if m and m.group(1) not in kept:
                os.remove(os.path.join(folder, f))
                print(f'removed {IMG}/{f}: no stop shows it now')
        if preview_dir:
            os.makedirs(preview_dir, exist_ok=True)
            shown.append(preview(name, d, preview_dir))
            if d['closeups']:
                sheets.append(closeup_sheet(name, d, preview_dir))
        print(f"{name}: {len(t['stops'])} stops, " + '; '.join(f"{s['title']} ({s['x']}, {s['y']})" for s in t['stops']))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write('\n')
    print(OUT)
    if len(shown) > 1:
        shown.append(contact_sheet(shown, preview_dir))
    for s in shown + sheets:
        print(s)
    return []
