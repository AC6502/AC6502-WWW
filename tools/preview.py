"""A quick picture of one build, rendered by KiCad: for checking that the pieces land, not the landing page's look.
Needs build123d (repos.use_venv) and KiCad 10.

  render(sc, out, cables_dir, cable_ids)   out/<build> 3-4.jpg and out/<build> Top.jpg, of a tools/scene.py Scene

KiCad renders a PCB, so the picture is a PCB file made for it: a board the size of everything in the build, which
stands for the table (its top face is where the plate's feet stand), and one footprint that holds every model. Each
board is KiCad's own STEP of it, from its repository's CAD/Models/, placed by the footprint's model offset and turn
(an upright card through a STEP file that holds it turned, tools/stepfile.py's wrap). Everything else is written as
STEP into the work folder: the plate's three layers in their colours, the tops and enclosure tops as clear acrylic,
the printed parts (the pico9918's video adapter's holder among them, with the adapter's own model from the KiCad
repository; and the buttons in the tops' holes, white, as every printed part a user presses is), the hardware
(tools/hardware.py's pieces, each model once), the breadboards (the KiCad repository's model), the enclosures' bases,
and the build's cables (tools/cables.py).
"""
import json, math, os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repos

COLOURS = {'white': (0.94, 0.94, 0.93), 'black': (0.07, 0.07, 0.08), 'acrylic': (0.85, 0.9, 0.95), 'printed': (0.1, 0.1, 0.11),
           'pressed': (0.92, 0.92, 0.90)}
SIZE = (1200, 800)
VIEWS = {'3-4': ['--side', 'top', '--rotate', '-58,0,-32', '--perspective'], 'Top': ['--side', 'top']}


def _trsf(x, y, z, rz=0, flip=False):
    from OCP.gp import gp_Trsf, gp_Vec, gp_Ax1, gp_Pnt, gp_Dir
    t = gp_Trsf()
    if rz:
        t.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(rz))
    if flip:
        f = gp_Trsf()
        f.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)), math.pi)
        t = f.Multiplied(t)
    m = gp_Trsf()
    m.SetTranslation(gp_Vec(x, y, z))
    return m.Multiplied(t)


def models(sc, work, cables_dir, cable_ids):
    """[(path, (dx, dy, dz), degrees, opacity)] in the scene's frame, the generated ones written into work."""
    import stepfile, hardware
    os.makedirs(work, exist_ok=True)
    out = []

    def one(name, parts, opacity=None):
        p = os.path.join(work, name + '.step')
        stepfile.write(p, name, parts)
        out.append((p, (0, 0, 0), 0, opacity))
    plate_cols = sc.a['plate'].get('colours', ['white'] * sc.a['plate']['layers'])
    one('plate', [(l, s, COLOURS[plate_cols[i]], None) for i, (l, s) in enumerate(sc.plate_layers())])
    tops = sc.tops()
    if tops:
        one('tops', [(l, s, COLOURS['acrylic'], None) for l, s in tops], 0.35)
    adapters = sc.video_adapters()
    one('printed parts', [(l, s, COLOURS['printed'], None) for l, s in sc.printed_parts() + sc.enclosure_bases() +
                          sc.cart_shells()] +
        [(l, s, COLOURS['printed'], None) for l, s, *_ in adapters] +
        [(l, s, COLOURS['pressed'], None) for l, s in sc.top_printed_parts()])
    for label, _, path, at, R in adapters:
        if abs(R[2][2] - 1) < 1e-9:                    # flat: KiCad's model offset and turn
            out.append((path, at, math.degrees(math.atan2(R[1][0], R[0][0])), None))
        else:                                           # standing on a card: a STEP of it placed, as a card is
            p = os.path.join(work, f"{label.replace(':', '')} placed.step")
            if not os.path.exists(p) or os.path.getmtime(p) < os.path.getmtime(path):
                from OCP.gp import gp_Trsf
                t = gp_Trsf()
                t.SetValues(R[0][0], R[0][1], R[0][2], at[0], R[1][0], R[1][1], R[1][2], at[1],
                            R[2][0], R[2][1], R[2][2], at[2])
                stepfile.wrap(path, p, t)
            out.append((p, (0, 0, 0), 0, None))
    pieces = {}
    for p in sc.hardware:
        pieces.setdefault(p.name, []).append(_trsf(p.x, -p.y, p.z, p.angle, not p.up))
    one('hardware', [(n, hardware._solid(hardware.piece(n)), hardware.DATA['colours'][hardware.piece(n).get('colour', 'nylon')], ts)
                     for n, ts in pieces.items()])
    for bb in sc.breadboards:
        m = os.path.join(repos.repo_dir(bb['repo']), 'Models', bb['model'] + '.stpZ')
        out.append((m, (bb['centre'][0], -bb['centre'][1], bb['z']), bb.get('angle', 0), None))
    for q in sc.boards:
        ft = q.flat_turn()
        if ft:
            out.append((q.step(), ft[:3], ft[3], None))
        else:
            p = os.path.join(work, f'{q.label} placed.step')
            if not os.path.exists(p) or os.path.getmtime(p) < os.path.getmtime(q.step()):
                stepfile.wrap(q.step(), p, q.trsf())
            out.append((p, (0, 0, 0), 0, None))
    for cid in cable_ids:
        out.append((os.path.join(cables_dir, f'{cid}.stpZ'), (0, 0, 0), 0, None))
    return out


def _pcb(path, box, ms, z_table):
    """The PCB file: a board over box (the scene's plan), its top face the table, and one footprint of models."""
    x0, y0, x1, y1 = box
    lines = []
    for p, (dx, dy, dz), deg, op in ms:
        lines.append(f'\t\t(model "{p}"{f" (opacity {op})" if op else ""} (offset (xyz {dx:.4f} {dy:.4f} {dz - z_table:.4f})) '
                     f'(scale (xyz 1 1 1)) (rotate (xyz 0 0 {-deg:.4f})))')
    text = f'''(kicad_pcb (version 20241229) (generator "pcbnew") (generator_version "10.0")
\t(general (thickness 1.6) (legacy_teardrops no))
\t(paper "A4")
\t(layers (0 "F.Cu" signal) (2 "B.Cu" signal) (1 "F.Mask" user) (3 "B.Mask" user) (5 "F.SilkS" user) (7 "B.SilkS" user) (25 "Edge.Cuts" user))
\t(setup
\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (color "#BDBDB8FF") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (color "#BDBDB8FF") (thickness 0.01))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "None")
\t\t\t(dielectric_constraints no)
\t\t)
\t\t(pad_to_mask_clearance 0)
\t)
\t(net 0 "")
\t(gr_rect (start {x0:.3f} {y0:.3f}) (end {x1:.3f} {y1:.3f}) (stroke (width 0.1) (type default)) (fill no) (layer "Edge.Cuts") (uuid "00000000-0000-0000-0000-000000000001"))
\t(footprint "Scene:Scene" (layer "F.Cu") (uuid "00000000-0000-0000-0000-000000000002") (at 0 0)
\t\t(property "Reference" "S1" (at 0 0 0) (layer "F.Fab") (hide yes) (uuid "00000000-0000-0000-0000-000000000003") (effects (font (size 1 1) (thickness 0.15))))
\t\t(property "Value" "Scene" (at 0 0 0) (layer "F.Fab") (hide yes) (uuid "00000000-0000-0000-0000-000000000004") (effects (font (size 1 1) (thickness 0.15))))
\t\t(attr board_only exclude_from_pos_files exclude_from_bom)
{chr(10).join(lines)}
\t)
)
'''
    open(path, 'w').write(text)


def plan_box(sc, margin=15):
    """The plan's box of everything in the build, y towards the front, as the PCB file's frame is."""
    xs, ys = [0, sc.W], [0, sc.H]
    for q in sc.boards:
        for x, y, _ in q.outline():
            xs.append(x)
            ys.append(-y)
    for en in sc.enclosures:
        ox, oy = en['at']
        xs += [ox, ox + en['g']['W']]
        ys += [oy, oy + en['g']['H']]
    return min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin


def render(sc, out, cables_dir, cable_ids, extra=None, name=None):
    """The build's 3/4 view and top view, as JPEGs in out: [paths]."""
    from PIL import Image
    name = name or sc.build_name
    work = os.path.join(repos.WORK, 'previews', name)
    ms = models(sc, work, cables_dir, cable_ids)
    box = plan_box(sc)
    os.makedirs(out, exist_ok=True)
    made = []
    with tempfile.TemporaryDirectory() as d:
        pcb = os.path.join(d, 'scene.kicad_pcb')
        _pcb(pcb, box, ms, sc.z_table)
        for view, args in VIEWS.items():
            png = os.path.join(d, f'{view}.png')
            r = subprocess.run([repos.KICAD_CLI, 'pcb', 'render', '-o', png, '-w', str(SIZE[0] * 2), '-h', str(SIZE[1] * 2),
                                '--quality', 'high', '--background', 'opaque', '--zoom', '0.95', *args, pcb],
                               capture_output=True, text=True)
            if r.returncode or not os.path.exists(png):
                raise SystemExit(f'{name} {view}: kicad-cli failed: {r.stderr[-400:]}')
            dst = os.path.join(out, f'{name} {view}.jpg')
            Image.open(png).convert('RGB').resize(SIZE, Image.LANCZOS).save(dst, quality=85)
            made.append(dst)
    return made
