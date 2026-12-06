"""A renderer tried for the stills and kept for comparison: Mitsuba 3, on a build's GLB (tools/assemble.py).

  work/render-venv/bin/python tools/render_mitsuba.py BUILD [--shots top,three-quarter,back] [--spp N] [--scale S] [--out DIR]
      [--variant metal_ad_rgb]

Mitsuba reads no glTF, so the GLB is flattened here: every mesh moved by its nodes into the model's frame and merged
by material, so the scene is one Mitsuba mesh a material. glTF's materials become Mitsuba's: the clear acrylic a smooth
dielectric (n from KHR_materials_ior) round an absorbing medium (KHR_materials_volume's attenuation, the edge's tint),
under the volumetric path tracer; everything else Mitsuba's principled BSDF, with the clearcoat. The light is
work/assembly/studio.hdr, turned to Mitsuba's mapping (tools/assemble.py writes it in three.js's). The camera is
work/assembly/BUILD/cameras.json's.

Mitsuba has no shadow catcher, so the shadow is two renders of the table, a plain white plane, with the machine and
without it, at half size, put under the machine rendered alone on transparent and toned by tools/composite.py. The variant is the Mac GPU's (Metal) by default: the CPU's (llvm) needs
an LLVM library this Mac doesn't have. Each still is OUT/mitsuba-<shot>.png (RGBA).
"""
import json, math, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assemble as asm                                   # its GLB reader
import composite                                         # the shadow and the tone

WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work')


def args():
    a = sys.argv[1:]
    o = {'build': a[0] if a and not a[0].startswith('--') else 'ACE', 'shots': 'top,three-quarter,back', 'spp': 256, 'scale': 1.0,
         'out': None, 'variant': 'metal_ad_rgb', 'batch': 16}
    i = 1 if a and not a[0].startswith('--') else 0
    while i < len(a):
        o[a[i].lstrip('-')] = a[i + 1]
        i += 2
    o['spp'], o['scale'], o['batch'] = int(o['spp']), float(o['scale']), int(o['batch'])
    o['out'] = o['out'] or os.path.join(WORK, 'renders', o['build'])
    return o


# ---------------------------------------------------------------------------------------------------------------------
# the GLB, flattened

def _local(n):
    if 'matrix' in n:
        return np.array(n['matrix']).reshape(4, 4).T
    M = np.eye(4)
    if 'scale' in n:
        M[:3, :3] = np.diag(n['scale'])
    if 'rotation' in n:
        x, y, z, w = n['rotation']
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                      [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        M[:3, :3] = R @ M[:3, :3]
    if 'translation' in n:
        M[:3, 3] = n['translation']
    return M


def flatten(path):
    """{material index: (positions, normals, faces)} in the model's frame, and the GLB's json."""
    j, binary = asm.read_glb(path)
    cache, out = {}, {}

    def prim(i):
        if i not in cache:
            p = j['meshes'][i]
            cache[i] = [(q['material'], asm._accessor(j, binary, q['attributes']['POSITION']),
                         asm._accessor(j, binary, q['attributes']['NORMAL']),
                         asm._accessor(j, binary, q['indices']).reshape(-1, 3)) for q in p['primitives']]
        return cache[i]

    def walk(i, P):
        n = j['nodes'][i]
        M = P @ _local(n)
        if 'mesh' in n:
            N = np.linalg.inv(M[:3, :3]).T
            flip = np.linalg.det(M[:3, :3]) < 0
            for mat, pos, nor, f in prim(n['mesh']):
                p = pos @ M[:3, :3].T + M[:3, 3]
                nn = nor @ N.T
                nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
                out.setdefault(mat, []).append((p, nn, f[:, ::-1] if flip else f))
        for c in n.get('children', []):
            walk(c, M)
    for r in j['scenes'][0]['nodes']:
        walk(r, np.eye(4))
    merged = {}
    for mat, parts in out.items():
        base, P, N, F = 0, [], [], []
        for p, nn, f in parts:
            P.append(p)
            N.append(nn)
            F.append(f.astype(np.int64) + base)
            base += len(p)
        merged[mat] = (np.concatenate(P), np.concatenate(N), np.concatenate(F))
    return merged, j


# ---------------------------------------------------------------------------------------------------------------------
# the scene

def bsdf(m):
    pbr = m['pbrMetallicRoughness']
    c = pbr['baseColorFactor'][:3]
    ext = m.get('extensions', {})
    if 'KHR_materials_transmission' in ext:
        return {'type': 'dielectric', 'int_ior': ext.get('KHR_materials_ior', {}).get('ior', 1.5), 'ext_ior': 1.0}
    b = {'type': 'principled', 'base_color': {'type': 'rgb', 'value': c}, 'metallic': pbr.get('metallicFactor', 1.0),
         'roughness': max(pbr.get('roughnessFactor', 1.0), 0.02), 'specular': 0.5}
    cc = ext.get('KHR_materials_clearcoat')
    if cc:
        b['clearcoat'] = cc['clearcoatFactor']
        b['clearcoat_gloss'] = 1 - cc['clearcoatRoughnessFactor']
    return b


def medium(m):
    v = m.get('extensions', {}).get('KHR_materials_volume')
    if not v:
        return None
    a = np.array(v['attenuationColor'], float)
    sigma = -np.log(np.clip(a, 1e-4, 1)) / v['attenuationDistance']
    return {'type': 'homogeneous', 'albedo': {'type': 'rgb', 'value': [0.0, 0.0, 0.0]},
            'sigma_t': {'type': 'rgb', 'value': [float(x / sigma.max()) for x in sigma]}, 'scale': float(sigma.max())}


def envmap(mi):
    """studio.hdr in Mitsuba's mapping: Mitsuba's u is atan2(x, -z) / 2 pi, three.js's atan2(z, x) / 2 pi + 0.5, a
    quarter turn apart."""
    b = mi.Bitmap(os.path.join(WORK, 'assembly', 'studio.hdr'))
    img = np.array(b, dtype=np.float32)[..., :3]
    img = np.roll(img, -img.shape[1] // 4, axis=1)
    return {'type': 'envmap', 'bitmap': mi.Bitmap(np.ascontiguousarray(img)), 'scale': 1.0}


def sensor(mi, s, size, rgba):
    T = mi.ScalarTransform4f
    film = {'type': 'hdrfilm', 'width': size[0], 'height': size[1], 'pixel_format': 'rgba' if rgba else 'rgb',
            'rfilter': {'type': 'gaussian'}}
    look = T().look_at(origin=s['position'], target=s['target'], up=s['up'])
    if s['camera'] == 'perspective':
        return {'type': 'perspective', 'fov': s['fov'], 'fov_axis': 'y', 'to_world': look, 'film': film,
                'near_clip': 0.01, 'far_clip': 100}
    hw, hh = s['half']
    # Mitsuba's orthographic camera sees [-1, 1] across the film's width and as much less down it as the film is
    # wide: its scale is the half width both ways
    return {'type': 'orthographic', 'to_world': look @ T().scale([hw, hw, 1]), 'film': film,
            'near_clip': 0.01, 'far_clip': 100}


def scene_dict(mi, meshes, j, s, size, what, table):
    """what: 'machine' (the machine alone, on transparent), 'with table' or 'table'."""
    d = {'type': 'scene', 'integrator': {'type': 'volpath', 'max_depth': 24, 'rr_depth': 12, 'hide_emitters': True},
         'sensor': sensor(mi, s, size, what == 'machine'), 'light': envmap(mi)}
    if what != 'table':
        for k, (p, n, f) in meshes.items():
            m = j['materials'][k]
            props = mi.Properties()
            props['bsdf'] = mi.load_dict(bsdf(m))
            md = medium(m)
            if md:
                props['interior'] = mi.load_dict(md)
            mesh = mi.Mesh(m['name'], len(p), len(f), props=props, has_vertex_normals=True)
            prm = mi.traverse(mesh)
            prm['vertex_positions'] = mi.Float(p.astype(np.float32).ravel())
            prm['vertex_normals'] = mi.Float(n.astype(np.float32).ravel())
            prm['faces'] = mi.UInt32(f.astype(np.uint32).ravel())
            prm.update()
            d[f'mesh{k}'] = mesh
    if what != 'machine':
        T = mi.ScalarTransform4f
        d['table'] = {'type': 'rectangle', 'to_world': T().translate([0.18, table, 0.14]) @ T().rotate([1, 0, 0], -90)
                      @ T().scale(4.0), 'bsdf': {'type': 'diffuse', 'reflectance': {'type': 'rgb', 'value': [0.8, 0.8, 0.8]}}}
    return d


def render(mi, d, spp, batch, size):
    sc = mi.load_dict(d)
    acc, n, seed = None, 0, 0
    while n < spp:
        k = min(batch, spp - n)
        img = np.array(mi.render(sc, spp=k, seed=seed), dtype=np.float64)
        acc = img * k if acc is None else acc + img * k
        n += k
        seed += 1
    return acc / n


def main():
    o = args()
    import mitsuba as mi
    mi.set_variant(o['variant'])
    os.makedirs(o['out'], exist_ok=True)
    os.makedirs(os.path.join(WORK, 'renders'), exist_ok=True)
    cams = json.load(open(os.path.join(WORK, 'assembly', o['build'], 'cameras.json')))
    t = time.time()
    meshes, j = flatten(os.path.join(WORK, 'assembly', o['build'], f"{o['build']}.glb"))
    tris = sum(len(f) for _, _, f in meshes.values())
    print(f'flattened {len(meshes)} meshes, {tris} triangles, in {time.time() - t:.1f} s')
    times = {}
    for shot in o['shots'].split(','):
        s = cams['shots'][shot]
        W, H = round(s['size'][0] * o['scale']), round(s['size'][1] * o['scale'])
        t = time.time()
        rgba = render(mi, scene_dict(mi, meshes, j, s, (W, H), 'machine', cams['table']), o['spp'], o['batch'], (W, H))
        t1 = time.time() - t
        # the shadow: the table lit with and without the machine, at half size (tools/composite.py)
        hw, hh = max(1, W // 2), max(1, H // 2)
        a = render(mi, scene_dict(mi, meshes, j, s, (hw, hh), 'with table', cams['table']), max(64, o['spp'] // 2), o['batch'], (hw, hh))
        b = render(mi, scene_dict(mi, meshes, j, s, (hw, hh), 'table', cams['table']), 64, o['batch'], (hw, hh))
        path = os.path.join(o['out'], f'mitsuba-{shot}.png')
        composite.still(rgba, a, b, path)
        times[shot] = {'machine': round(t1, 1), 'total': round(time.time() - t, 1)}
        print(f"{shot}: {path} in {times[shot]['total']} s (the machine {t1:.1f} s), {o['spp']} spp")
    json.dump({'renderer': 'mitsuba', 'version': mi.__version__, 'variant': o['variant'], 'spp': o['spp'], 'seconds': times},
              open(os.path.join(o['out'], 'mitsuba-times.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
