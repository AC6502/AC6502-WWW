#!/usr/bin/env python3
"""Builds the renders' pieces from the five KiCad repositories, into work/, and checks them.

  build.py hardware            work/hardware/: a STEP of every piece of nylon hardware and every rubber foot
  build.py cables [ID ...]     work/cables/: each modeled cable (or those named), gzipped STEP in its build's frame
  build.py previews [BUILD ...] [--out DIR]
                               a 3/4 view and a top view of each build with cables (or those named), rendered by KiCad,
                               into work/previews/ or DIR
  build.py check [hardware|printed|cables]
                               hardware: every plate's hardware placed piece by piece against its mounting drawing's
                               counts, in all seven builds, and each enclosure's in the builds against its base's
                               drawing's count; printed: every printed part a top's data calls for (a Reset Button, a
                               joystick's Buttons and D-pad) placed on its switch, through its hole without touching
                               the top and standing above it; cables: each modeled cable fitted against its build, no
                               overlap allowed. All three with no name. Exit 1 on any fault.
  build.py assemble [BUILD ...]
                               work/assembly/<BUILD>/<BUILD>.glb: the build as one 3D model, every part a named node, with
                               work/assembly/studio.hdr, the renders' light (tools/assemble.py): ACE, COB, DEV, KIM, VCS.
                               Run it after a change in a KiCad repository, about a minute a build: it names the parts
                               that differ, the only reason to render again, or says that nothing changed
  build.py cameras [BUILD ...]  work/assembly/<BUILD>/cameras.json again from its GLB, after tools/cameras.json changes
  build.py closeups [BUILD ...] [--samples N] [--all] [--option NAME] [--stops SLUG,...] [--out DIR]
                               the tour's close-ups: each stop's camera framed on its parts from the boards' data
                               (tools/tours.py), into work/closeups/<BUILD>/cameras.json, and rendered through it by
                               Blender (tools/render_blender.py) from the build's GLB, or from the variant of it a
                               stop's closeup asks for (a COB card lifted, or alone in its Backplane), into
                               work/closeups/<BUILD>/: only the stops with no close-up yet or whose camera or variant
                               changed, or just the stops named by --stops (their slugs, as video), or with --all every
                               one; 512 samples unless --samples says otherwise. build.py tours then puts them into
                               the site. With --out DIR, a trial, into DIR/<BUILD>/ only; --option NAME, which needs
                               it, renders each stop that gives that option with it.
  build.py tours [BUILD ...] [--preview DIR]
                               the landing page's tour (tools/tours.py): each stop of tools/tours.json placed on the
                               build's top still (work/stills/) from the boards' data, into site/data/generated/tours.json,
                               with the stills' web copies in site/public/img/tour/, and each stop's close-up, where
                               work/closeups/ has it, with its web copies beside them; with --preview, each still with its
                               points drawn on it, a contact sheet, and a sheet of each build's close-ups, into DIR. Exit 1
                               on any fault; a build with a fault keeps the tour it has, and the others are written.
  build.py pictures [NAME ...] [--builds B,...] [--samples N] [--out DIR]
                               the landing page's pictures made from a variant of a build (tools/cameras.json's
                               pictures: exploded, each build taken apart; cart, the cart in its shell), each through
                               its shot, into work/stills/<BUILD>/ as <BUILD>-<NAME>.png, or DIR; 512 samples unless
                               --samples says otherwise
  build.py ports [BUILD ...]    the Ports section's diagrams (tools/ports.py): each build in plan from the boards' data,
                               joined to what plugs into it (tools/ports.json), into site/public/img/ports/<build>.svg,
                               and its entry in site/data/builds/<build>.json
  build.py list                what there is to build

Every folder it writes gets a sources.json: what it made and the commit of each KiCad repository it was made from.
It runs under AC6502-FORGE's Python environment, which has build123d (tools/repos.py says where).
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repos

# the builds a preview shows: (repository, plate, build, the name the pictures go by)
BUILDS = [('ACE', 'ACE Single-Board Plate', 'ACE', 'ACE'), ('COB', 'COB Multi-Board Plate', 'COB', 'COB'),
          ('DEV', 'DEV Multi-Board Plate', 'DEV', 'DEV'), ('KIM', 'KIM Multi-Board Plate', 'Four-board build', 'KIM four-board'),
          ('VCS', 'VCS Multi-Board Plate', 'VCS', 'VCS three-board'), ('VCS', 'VCS Single-Board Plate', 'VCS Board', 'VCS Board')]


def hardware():
    import hardware as hw
    folder = os.path.join(repos.WORK, 'hardware')
    made = hw.write_models(folder)
    repos.record(folder, made)
    print(f'{len(made)} hardware models in {folder}')


def cables(ids):
    import cables as cb
    folder = os.path.join(repos.WORK, 'cables')
    made = []
    for c in cb.cables():
        if not c.get('model') or (ids and c['id'] not in ids):
            continue
        t = time.time()
        path, n = cb.make(c, folder)
        rt = cb.route(c)
        made.append(os.path.basename(path))
        print(f"{c['id']}: {rt.length():.1f} mm, {n / 1024:.1f} KB ({time.time() - t:.0f} s)")
        for note in getattr(rt, 'notes', []):
            print(f'  NOTE {note}')
    repos.record(folder, made)


def previews(names, out):
    import cables as cb, preview, scene
    folder = out or os.path.join(repos.WORK, 'previews')
    cdir = os.path.join(repos.WORK, 'cables')
    made = []
    for repo, plate, build, name in BUILDS:
        if names and name not in names:
            continue
        ids = [c['id'] for c in cb.cables() if c.get('model') and c['repo'] == repo and c['model']['build'] == build]
        missing = [i for i in ids if not os.path.exists(os.path.join(cdir, f'{i}.stpZ'))]
        if missing:
            cables(missing)
        t = time.time()
        made += preview.render(scene.load(repo, plate, build), folder, cdir, ids, name=name)
        print(f'{name}: {time.time() - t:.0f} s')
    repos.record(folder, [os.path.basename(m) for m in made])
    for m in made:
        print(m)


def assemble(names):
    import assemble as asm
    for name in names or list(asm.BUILDS):
        if name not in asm.BUILDS:
            raise SystemExit(f'No build {name!r} to assemble: {", ".join(asm.BUILDS)}')
        t = time.time()
        out, log = asm.assemble(name)
        for group, label in log:
            print(f'  {group}: {label}')
        print(f'{out}: {os.path.getsize(out) / 1e6:.1f} MB ({time.time() - t:.0f} s)')


def closeups(names, samples, every=False, option=None, only=None, out=None):
    """Each build's close-ups: their cameras from tools/tours.py, and those due (tools/tours.py's closeups_due, or all
    of them with every) rendered in one Blender run for each GLB they're rendered from (the GLB is read once): the
    build's own, or a variant of it a stop's closeup asks for (a card lifted, or left alone in its Backplane:
    tools/assemble.py's variant_glb, made once and kept). only: just the stops named (their slugs). A trial: out, the
    folder they go in instead of work/closeups/; option, the option to use in each stop that gives it."""
    import subprocess, assemble, tours
    ok = True
    trial = bool(option or out)
    for name in names or list(tours.DATA['builds']):
        glb = os.path.join(repos.WORK, 'assembly', name, f'{name}.glb')
        if not os.path.exists(glb):
            raise SystemExit(f'No {glb}: python3 tools/build.py assemble {name} first')
        folder = os.path.join(out, name) if trial and out else None
        if trial and not folder:
            raise SystemExit('closeups: --option is a trial and needs --out DIR, so it never replaces a close-up')
        path, shots, faults = tours.write_closeup_cameras(name, option, folder)
        for f in faults:
            print('FAULT', f)
        if faults:
            ok = False
            continue
        folder = os.path.dirname(path)
        if only:
            missing = [k for k in only if k not in shots]
            if missing:
                raise SystemExit(f"{name}: no stop {', '.join(missing)} ({', '.join(shots)})")
        due = {k: 'all asked for' for k in shots if not only or k in only} if every or only or trial else \
            tours.closeups_due(name, shots)
        for k, why in due.items():
            print(f'  {k}: {why}')
        if not due:
            print(f'{name}: every close-up is up to date ({folder})')
            continue
        cams = json.load(open(path))['shots']
        runs = {}                                     # the GLB each is rendered from: the build's, or a variant's
        for k in due:
            v = cams[k].get('variant')
            runs.setdefault(json.dumps(v, sort_keys=True) if v else '', []).append(k)
        t = time.time()
        for key, ks in runs.items():
            src = assemble.variant_glb(name, json.loads(key)) if key else glb
            if key:
                print(f'  {", ".join(ks)}: from {os.path.relpath(src, repos.WWW)}')
            r = subprocess.run([repos.BLENDER, '-b', '--python-exit-code', '1', '-P',
                                os.path.join(os.path.dirname(os.path.abspath(__file__)), 'render_blender.py'), '--', name,
                                '--cameras', path, '--shots', ','.join(ks), '--out', folder, '--name', name,
                                '--samples', str(samples), '--fade', 'no', '--glb', src], capture_output=True, text=True)
            # Blender's own progress is long; its lines from render_blender.py are the ones worth showing
            for line in r.stdout.splitlines():
                if line.startswith('imported in') or any(line.startswith(f'{k}: ') for k in ks):
                    print(f'  {line}')
            if r.returncode:
                print(r.stdout[-3000:], r.stderr[-3000:])
                raise SystemExit(f'{name}: Blender failed')
        repos.record(folder, [f'{name}-{k}.png' for k in (due if trial else shots)] +
                     [f'{name}-cameras.json', f'{name}-times.json'])
        print(f'{name}: {len(due)} of {len(shots)} close-ups rendered into {folder} ({time.time() - t:.0f} s)')
    return ok


def pictures(names, builds=None, samples=512, out=None):
    """tools/cameras.json's pictures (all of them, or those named): each build's variant (tools/assemble.py's
    variant_glb, made once and kept) rendered through the picture's shot, framed on the variant, into
    work/stills/<BUILD>/<BUILD>-<NAME>.png, or out/<BUILD>/ for a trial."""
    import subprocess, assemble
    spec = assemble.CAMERAS['pictures']
    for name in names or [k for k in spec if not k.startswith('_')]:
        if name not in spec:
            raise SystemExit(f"No picture {name!r}: {', '.join(k for k in spec if not k.startswith('_'))}")
        p = spec[name]
        for b in builds or p['builds']:
            t = time.time()
            glb = assemble.variant_glb(b, p['variant'])
            cams = os.path.join(os.path.dirname(glb), 'cameras.json')
            # framed again every time, from the variant as it is, so a changed tools/cameras.json shot reaches it
            table = json.load(open(cams))['table']
            with open(cams, 'w') as f:
                json.dump(assemble.cameras(glb, table, tight=True), f, indent=1)
            folder = os.path.join(out, b) if out else os.path.join(repos.WORK, 'stills', b)
            r = subprocess.run([repos.BLENDER, '-b', '--python-exit-code', '1', '-P',
                                os.path.join(os.path.dirname(os.path.abspath(__file__)), 'render_blender.py'), '--', b,
                                '--cameras', cams, '--shots', p['shot'], '--out', folder, '--name', f'{b}-{name}',
                                '--samples', str(samples), '--glb', glb], capture_output=True, text=True)
            for line in r.stdout.splitlines():
                if line.startswith(('imported in', 'decal ', f"{p['shot']}: ")):
                    print(f'  {line}')
            if r.returncode:
                print(r.stdout[-3000:], r.stderr[-3000:])
                raise SystemExit(f'{b} {name}: Blender failed')
            png = os.path.join(folder, f"{b}-{name}-{p['shot']}.png")
            final = os.path.join(folder, f'{b}-{name}.png')
            os.replace(png, final)
            if not out:
                repos.record(folder, [f'{b}-{name}.png', f'{b}-{name}-cameras.json', f'{b}-{name}-times.json'])
            print(f'{b} {name}: {final} ({time.time() - t:.0f} s)')
    return True


def check(what):
    bad = 0
    if what in (None, 'hardware'):
        import hardware as hw
        f = hw.check()
        for x in f:
            print('FAULT', x)
        bad += len(f)
        print(f'hardware: {len(hw.plates())} plates, {len(f)} faults')
        import scene
        n, f = 0, []
        for repo, plate, build, name in BUILDS:
            if any(b.get('enclosure') for b in scene.DATA['builds'].get(f'{repo}|{build}', {}).get('boards', [])):
                sc = scene.load(repo, plate, build)
                n += len(sc.enclosures)
                f += sc.enclosure_faults()
        for x in f:
            print('FAULT', x)
        bad += len(f)
        print(f'enclosures: {n} in the builds, {len(f)} faults')
    if what in (None, 'printed'):
        import scene
        n, f = 0, []
        for repo, plate, build, name in BUILDS:
            sc = scene.load(repo, plate, build)
            n += len(sc.top_printed()[0])
            f += [f'{name}: {x}' for x in sc.top_printed_faults()]
        for x in f:
            print('FAULT', x)
        bad += len(f)
        print(f'printed parts in the tops: {n} placed in the {len(BUILDS)} builds, {len(f)} faults')
    if what in (None, 'cables'):
        import cables as cb
        modeled = [c for c in cb.cables() if c.get('model')]
        n = 0
        for c in modeled:
            others = [o for o in modeled if o is not c and o['repo'] == c['repo'] and o['model']['build'] == c['model']['build']]
            f = {k: v for k, v in cb.fit(c, others).items() if not k.startswith('in its socket')}
            for k, v in f.items():
                print(f"FAULT {c['id']}: {v:.3f} mm³, {k}")
            n += len(f)
        bad += n
        print(f'cables: {len(modeled)} modeled, {n} overlaps')
    return bad == 0


def main(args):
    repos.use_venv()
    if not args or args[0] == 'list':
        import cables as cb
        print('hardware: every piece hardware.json describes')
        print('cables:', ', '.join(c['id'] for c in cb.cables() if c.get('model')))
        print('previews:', ', '.join(b[3] for b in BUILDS))
        import assemble as asm
        print('assemble:', ', '.join(asm.BUILDS))
        import tours
        print('closeups:', ', '.join(tours.DATA['builds']))
        print('tours:', ', '.join(tours.DATA['builds']))
        return True
    cmd, rest = args[0], args[1:]
    if cmd == 'hardware':
        hardware()
    elif cmd == 'cables':
        cables(rest)
    elif cmd == 'previews':
        out = None
        if '--out' in rest:
            i = rest.index('--out')
            out, rest = rest[i + 1], rest[:i] + rest[i + 2:]
        previews(rest, out)
    elif cmd == 'assemble':
        assemble(rest)
    elif cmd == 'cameras':
        import assemble as asm
        for name in rest or list(asm.BUILDS):
            asm.write_cameras(name)
            print(f'{name}: cameras.json')
    elif cmd == 'closeups':
        samples, every = 512, '--all' in rest
        rest = [r for r in rest if r != '--all']
        opts = {}
        for flag in ('--samples', '--option', '--stops', '--out'):
            if flag in rest:
                i = rest.index(flag)
                opts[flag], rest = rest[i + 1], rest[:i] + rest[i + 2:]
        return closeups(rest, int(opts.get('--samples', samples)), every, opts.get('--option'),
                        opts['--stops'].split(',') if '--stops' in opts else None, opts.get('--out'))
    elif cmd == 'tours':
        import tours
        out = None
        if '--preview' in rest:
            i = rest.index('--preview')
            out, rest = rest[i + 1], rest[:i] + rest[i + 2:]
        faults = tours.make(rest, out)
        for f in faults:
            print('FAULT', f)
        return not faults
    elif cmd == 'ports':
        import ports
        for name in rest or list(ports.SPEC['builds']):
            path, vb = ports.diagram(name)
            entry = ports.site_entry(name, vb)
            print(f'{name}: {path} ({vb[2]:.0f} x {vb[3]:.0f} mm), {entry}')
    elif cmd == 'pictures':
        opts = {}
        for flag in ('--samples', '--out', '--builds'):
            if flag in rest:
                i = rest.index(flag)
                opts[flag], rest = rest[i + 1], rest[:i] + rest[i + 2:]
        return pictures(rest, opts['--builds'].split(',') if '--builds' in opts else None,
                        int(opts.get('--samples', 512)), opts.get('--out'))
    elif cmd == 'check':
        return check(rest[0] if rest else None)
    else:
        sys.exit(__doc__)
    return True


if __name__ == '__main__':
    sys.exit(0 if main(sys.argv[1:]) else 1)
