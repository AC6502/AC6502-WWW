"""A trial renderer for C10c: Blender's Cycles, in the background, on a build's GLB (tools/assemble.py).

  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/render_blender.py -- BUILD [--shots hero,top]
      [--samples N] [--scale S] [--out DIR]

It imports work/assembly/BUILD/BUILD.glb as it is (Blender's glTF importer reads its clear acrylic's transmission,
volume and IOR, and the opaque acrylic's clearcoat), lights it with work/assembly/studio.hdr (tools/look.json's
softboxes), frames each shot by work/assembly/BUILD/cameras.json, and renders on the Mac's GPU (Metal) with film
transparency and a shadow catcher at the table, so a still is the machine and its shadow on transparent. Its tone is
AgX, as tools/look.json says. Each still is OUT/blender-<shot>.png (RGBA), OUT the scratch folder it's given or
work/renders/BUILD. No .blend file is kept: this script is the scene.
"""
import json, math, os, sys, time
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(os.path.dirname(HERE), 'work')
LOOK = json.load(open(os.path.join(HERE, 'look.json')))


def args():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    o = {'build': a[0] if a else 'ACE', 'shots': 'hero,top', 'samples': 512, 'scale': 1.0, 'out': None}
    i = 1
    while i < len(a):
        o[a[i].lstrip('-')] = a[i + 1]
        i += 2
    o['samples'], o['scale'] = int(o['samples']), float(o['scale'])
    o['out'] = o['out'] or os.path.join(WORK, 'renders', o['build'])
    return o


def bl(p):
    """glTF's frame (y up, z front) into Blender's (z up, y back), as its importer turns the model."""
    return Vector((p[0], -p[2], p[1]))


def setup(o):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    t = time.time()
    bpy.ops.import_scene.gltf(filepath=os.path.join(WORK, 'assembly', o['build'], f"{o['build']}.glb"))
    print(f'imported in {time.time() - t:.1f} s')
    cams = json.load(open(os.path.join(WORK, 'assembly', o['build'], 'cameras.json')))

    # the light: the studio's environment, as tools/assemble.py writes it in three.js's mapping, which is Blender's
    # once its importer has turned y up into z up
    w = bpy.data.worlds.new('Studio')
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    env = nt.nodes.new('ShaderNodeTexEnvironment')
    env.image = bpy.data.images.load(os.path.join(WORK, 'assembly', 'studio.hdr'))
    bg = nt.nodes['Background']
    nt.links.new(env.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.0

    # the table: a shadow catcher
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, cams['table']))
    bpy.context.object.name = 'Table (shadow catcher)'
    bpy.context.object.is_shadow_catcher = True

    # Cycles on the GPU
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    sc.cycles.device = 'GPU'
    sc.cycles.samples = o['samples']
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 16
    sc.cycles.transmission_bounces = 16
    sc.cycles.glossy_bounces = 8
    sc.cycles.transparent_max_bounces = 16
    sc.cycles.sample_clamp_indirect = 10.0
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.render.image_settings.color_depth = '8'
    sc.view_settings.view_transform = 'AgX' if LOOK['light']['tone'] == 'agx' else 'Standard'
    sc.view_settings.look = 'None'
    sc.view_settings.exposure = LOOK['light']['exposure']
    return sc, cams


def camera(sc, s, scale):
    data = bpy.data.cameras.new('Camera')
    cam = bpy.data.objects.new('Camera', data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    pos, target, up = bl(s['position']), bl(s['target']), bl(s['up'])
    f = (target - pos).normalized()
    r = f.cross(up).normalized()
    u = r.cross(f)
    m = Matrix((r, u, -f)).transposed().to_4x4()
    m.translation = pos
    cam.matrix_world = m
    W, H = s['size']
    sc.render.resolution_x, sc.render.resolution_y = round(W * scale), round(H * scale)
    sc.render.resolution_percentage = 100
    data.clip_start, data.clip_end = 0.01, 100
    if s['camera'] == 'perspective':
        data.sensor_fit = 'VERTICAL'
        data.angle_y = math.radians(s['fov'])
    else:
        data.type = 'ORTHO'
        data.ortho_scale = 2 * max(s['half'])
    return cam


def main():
    o = args()
    os.makedirs(o['out'], exist_ok=True)
    sc, cams = setup(o)
    times = {}
    for shot in o['shots'].split(','):
        if sc.camera:
            bpy.data.objects.remove(sc.camera)
        camera(sc, cams['shots'][shot], o['scale'])
        sc.render.filepath = os.path.join(o['out'], f'blender-{shot}.png')
        t = time.time()
        bpy.ops.render.render(write_still=True)
        times[shot] = round(time.time() - t, 1)
        print(f"{shot}: {sc.render.filepath} in {times[shot]} s, {o['samples']} samples")
    json.dump({'renderer': 'blender', 'version': bpy.app.version_string, 'samples': o['samples'], 'seconds': times},
              open(os.path.join(o['out'], 'blender-times.json'), 'w'), indent=1)


main()
