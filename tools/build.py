#!/usr/bin/env python3
"""Builds the renders' pieces from the five KiCad repositories, into work/, and checks them.

  build.py hardware            work/hardware/: a STEP of every piece of nylon hardware and every rubber foot
  build.py cables [ID ...]     work/cables/: each modelled cable (or those named), gzipped STEP in its build's frame
  build.py previews [BUILD ...] [--out DIR]
                               a 3/4 view and a top view of each build with cables (or those named), rendered by KiCad,
                               into work/previews/ or DIR
  build.py check [hardware|cables]
                               hardware: every plate's hardware placed piece by piece against its mounting drawing's
                               counts, in all seven builds, and each enclosure's in the builds against its base's
                               drawing's count; cables: each modelled cable fitted against its build, no overlap
                               allowed. Both with no name. Exit 1 on any fault.
  build.py assemble [BUILD ...]
                               work/assembly/<BUILD>/<BUILD>.glb: the build as one 3D model, every part a named node, with
                               work/assembly/studio.hdr, the renders' light (tools/assemble.py): ACE, COB, DEV, KIM, VCS
  build.py cameras [BUILD ...]  work/assembly/<BUILD>/cameras.json again from its GLB, after tools/cameras.json changes
  build.py closeups [BUILD ...] [--samples N] [--all]
                               the tour's close-ups: each stop's camera framed on its parts from the boards' data
                               (tools/tours.py), into work/closeups/<BUILD>/cameras.json, and rendered through it by
                               Blender (tools/render_blender.py) from the build's GLB, into work/closeups/<BUILD>/: only
                               the stops with no close-up yet or whose camera changed, every stop when the close-ups are
                               older than the boards' data, or with --all; 512 samples unless --samples says otherwise.
                               build.py tours then puts them into the site.
  build.py tours [BUILD ...] [--preview DIR]
                               the landing page's tour (tools/tours.py): each stop of tools/tours.json placed on the
                               build's top still (work/stills/) from the boards' data, into site/data/generated/tours.json,
                               with the stills' web copies in site/public/img/tour/, and each stop's close-up, where
                               work/closeups/ has it, with its web copies beside them; with --preview, each still with its
                               points drawn on it, a contact sheet, and a sheet of each build's close-ups, into DIR. Exit 1
                               on any fault, writing nothing.
  build.py list                what there is to build

Every folder it writes gets a sources.json: what it made and the commit of each KiCad repository it was made from.
It runs under 6502-ACE's Python environment, which has build123d (tools/repos.py says where).
"""
import os, sys, time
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


def closeups(names, samples, every=False):
    """Each build's close-ups: their cameras from tools/tours.py, and those due (tools/tours.py's closeups_due, or all
    of them with every) rendered in one Blender run (the GLB is read once)."""
    import subprocess, tours
    ok = True
    for name in names or list(tours.DATA['builds']):
        glb = os.path.join(repos.WORK, 'assembly', name, f'{name}.glb')
        if not os.path.exists(glb):
            raise SystemExit(f'No {glb}: python3 tools/build.py assemble {name} first')
        path, shots, faults = tours.write_closeup_cameras(name)
        for f in faults:
            print('FAULT', f)
        if faults:
            ok = False
            continue
        folder = os.path.dirname(path)
        due = {k: 'all asked for' for k in shots} if every else tours.closeups_due(name, shots)
        for k, why in due.items():
            print(f'  {k}: {why}')
        if not due:
            print(f'{name}: every close-up is up to date ({folder})')
            continue
        t = time.time()
        r = subprocess.run([repos.BLENDER, '-b', '--python-exit-code', '1', '-P',
                            os.path.join(os.path.dirname(os.path.abspath(__file__)), 'render_blender.py'), '--', name,
                            '--cameras', path, '--shots', ','.join(due), '--out', folder, '--name', name,
                            '--samples', str(samples), '--fade', 'no'], capture_output=True, text=True)
        # Blender's own progress is long; its lines from render_blender.py are the ones worth showing
        for line in r.stdout.splitlines():
            if line.startswith('imported in') or any(line.startswith(f'{k}: ') for k in due):
                print(f'  {line}')
        if r.returncode:
            print(r.stdout[-3000:], r.stderr[-3000:])
            raise SystemExit(f'{name}: Blender failed')
        repos.record(folder, [f'{name}-{k}.png' for k in shots] + [f'{name}-cameras.json', f'{name}-times.json'])
        print(f'{name}: {len(due)} of {len(shots)} close-ups rendered into {folder} ({time.time() - t:.0f} s)')
    return ok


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
    if what in (None, 'cables'):
        import cables as cb
        modelled = [c for c in cb.cables() if c.get('model')]
        n = 0
        for c in modelled:
            others = [o for o in modelled if o is not c and o['repo'] == c['repo'] and o['model']['build'] == c['model']['build']]
            f = {k: v for k, v in cb.fit(c, others).items() if not k.startswith('in its socket')}
            for k, v in f.items():
                print(f"FAULT {c['id']}: {v:.3f} mm³, {k}")
            n += len(f)
        bad += n
        print(f'cables: {len(modelled)} modelled, {n} overlaps')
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
        if '--samples' in rest:
            i = rest.index('--samples')
            samples, rest = int(rest[i + 1]), rest[:i] + rest[i + 2:]
        return closeups(rest, samples, every)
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
    elif cmd == 'check':
        return check(rest[0] if rest else None)
    else:
        sys.exit(__doc__)
    return True


if __name__ == '__main__':
    sys.exit(0 if main(sys.argv[1:]) else 1)
