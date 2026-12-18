"""The renderer for the stills: Blender's Cycles, in the background, on a build's GLB (tools/assemble.py).

  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/render_blender.py -- BUILD [--shots top,three-quarter,back]
      [--samples N] [--scale S] [--out DIR] [--name blender] [--acrylic thin|gltf] [--tone port|blender]
      [--guides albedo-normal|albedo|none|off] [--table catcher|lit] [--cameras FILE] [--fade yes|no] [--glb FILE]
      [--frost F] [--edges none|walls|round|pipe] [--border X0,Y0,X1,Y1] [--exposure EV] [--studio FILE]

It imports work/assembly/BUILD/BUILD.glb (or --glb FILE, a variant of the build made for one close-up) as it is
(Blender's glTF importer reads its clear acrylic's transmission, volume and IOR, and the opaque acrylic's clearcoat),
lights it with work/assembly/studio.hdr (tools/look.json's softboxes), frames each shot by
work/assembly/BUILD/cameras.json, and renders on the Mac's GPU (Metal) with film transparency and a shadow catcher at
the table, so a still is the machine and its shadow on transparent. Each still
is OUT/<name>-<shot>.png (RGBA), OUT the scratch folder it's given or work/renders/BUILD, with OUT/<name>-cameras.json,
the cameras it was rendered with. No .blend file is kept: this script is the scene. A decals.json beside the GLB (a
variant with a cart's sticker: tools/assemble.py) lays each image on its object (decals).

--cameras FILE reads the shots from another file of the same form instead: the tour's close-ups
(work/closeups/BUILD/cameras.json, which tools/build.py closeups writes and then renders with this script). --fade no
leaves out the shadow's fade at the frame's edge (tools/composite.py's edge_fade), which a close-up doesn't want: the
machine runs off every side of its frame, and faded it would show a dark border.

The clear top (--acrylic thin, the default). As imported, the top is refractive glass, and Cycles with its caustics
off treats refractive glass as opaque to shadow rays: the board under a 3 mm sheet is then lit only indirectly and
reads dark and washed out, where Mitsuba and three.js show it bright. So the top becomes a thin sheet: shadow rays go
straight through (a transparent BSDF), and every other ray sees a Fresnel mix (n 1.49) of a sharp glossy reflection
over transparent, the transparent tinted as 3 mm of acrylic tints (the importer's volume absorption is dropped: see
thin_acrylic). A 3 mm flat sheet barely shifts what's under it, so the missing refraction doesn't show. --acrylic gltf keeps the importer's glass.

Frost (tools/look.json's frost on the clear acrylic, or --frost F for a trial without changing it): a clear sheet in
this dark studio mirrors almost nothing a camera sees, and the top all but vanishes. Frost roughens its reflection,
so the softboxes it does catch spread into a soft sheen across it, and scatters a share of the light that would go
straight through: half on through the sheet, blurred, and half back, where the softboxes light it as a faint milky
veil. look.json's frosted gives the roughness and the scattered share at frost 1; frost scales both from clear.

Edges (tools/look.json's edges on the clear acrylic, or --edges for a trial without changing it): the thin sheet
shades every face alike, the cut side walls of its outline and its openings too, so the top's edges barely show. A
real sheet's edges show because of its 3 mm of thickness: light refracts into a wall, runs along the sheet and is
tinted blue-green on the way, and the slightly rounded corner between a face and a wall catches a light as a thin
line. walls gives the side walls (the faces whose geometric normal lies near the horizontal) real glass, refracting at
n 1.49 and tinted as look.json's edge path of acrylic tints, while the broad faces stay the thin sheet and shadow rays
still pass through both. round is walls with that corner rounded too: a bevel of look.json's edge round (mm) on the
normal, so each edge catches a highlight. pipe is round with the light run along the sheet as well: a ray that has
refracted in through a wall meets the faces from inside as glass, so past the critical angle it is reflected whole
and travels between them, as in a real sheet, and the edge shows that light, tinted, where the thin sheet would let it
straight out; a ray that came in through a face still sees the thin sheet. none (the default) is the thin sheet
alone.

--exposure EV and --studio FILE are trials of the light without changing tools/look.json or the shared studio:
EV stops in place of look.json's exposure, and FILE a Radiance HDR in place of work/assembly/studio.hdr (one
tools/assemble.py's studio_hdr wrote from a changed light).

--border X0,Y0,X1,Y1 renders only that box of each shot, in its pixels from the top left, cropped to it: a trial of a
detail at full resolution, never a still.

The denoiser is Open Image Denoise with albedo and normal guides, prefiltered (--guides). With the thin sheet the
guides see through the top to the board, as they can't through refractive glass.

The tone (--tone blender, the default) is Blender's own AgX, which shows the darks darker: the black mask reads near
black, as the made boards do (the owner's pick from the trials, 2026-12-09). --tone port is the one the Mitsuba and
three.js trial stills have: Cycles writes the linear render as EXR, and tools/composite.py's AgX (three.js's) makes
the PNG, which lifts the darks.
"""
import json, math, os, sys, time
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(os.path.dirname(HERE), 'work')
LOOK = json.load(open(os.path.join(HERE, 'look.json')))


def args():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    o = {'build': a[0] if a else 'ACE', 'shots': 'top,three-quarter,back', 'samples': 512, 'scale': 1.0, 'out': None,
         'name': 'blender', 'acrylic': 'thin', 'tone': 'blender', 'guides': 'albedo-normal', 'table': 'catcher',
         'cameras': None, 'fade': 'yes', 'frost': None, 'glb': None, 'edges': None, 'border': None, 'exposure': None,
         'studio': None}
    i = 1
    while i < len(a):
        o[a[i].lstrip('-')] = a[i + 1]
        i += 2
    o['samples'], o['scale'] = int(o['samples']), float(o['scale'])
    o['frost'] = None if o['frost'] is None else float(o['frost'])
    if o['exposure'] is not None:
        LOOK['light']['exposure'] = float(o['exposure'])
    o['studio'] = o['studio'] or os.path.join(WORK, 'assembly', 'studio.hdr')
    o['glb'] = o['glb'] or os.path.join(WORK, 'assembly', o['build'], f"{o['build']}.glb")
    o['out'] = o['out'] or os.path.join(WORK, 'renders', o['build'])
    o['cameras'] = o['cameras'] or os.path.join(WORK, 'assembly', o['build'], 'cameras.json')
    return o


def bl(p):
    """glTF's frame (y up, z front) into Blender's (z up, y back), as its importer turns the model."""
    return Vector((p[0], -p[2], p[1]))


def thin_acrylic(mat, volume_kept=False, frost=None, edges=None):
    """The clear top as a thin sheet: shadow rays through, everything else a Fresnel mix of glossy over transparent,
    the transparent faintly tinted as 3 mm of the sheet tints (tools/look.json's attenuation). The importer's volume
    absorption is dropped unless volume_kept: under a transparent surface Cycles' volume stack loses track of inside
    and outside through the top's many window walls, and the board under it goes black, in layered ghosts. frost and
    edges, when given, stand in for look.json's (the docstring at the top says what each does)."""
    m = LOOK['materials']['Acrylic, clear']
    nt = mat.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
    volume = out.inputs['Volume'].links[0].from_socket if out.inputs['Volume'].links else None
    if not volume_kept:
        volume = None
    keep = {out.name} | ({volume.node.name} if volume is not None else set())
    for n in [n for n in nt.nodes if n.name not in keep]:      # bpy wrappers aren't identical objects: by name
        nt.nodes.remove(n)
    out = nt.nodes[out.name]
    N = nt.nodes.new
    path = N('ShaderNodeLightPath')
    geo = N('ShaderNodeNewGeometry')
    fres = N('ShaderNodeFresnel')
    # Cycles' Fresnel takes 1 / IOR on a back face, which a thin sheet's ray (unbent, so still at its first angle)
    # meets past the critical angle: total internal reflection, rays bouncing between the faces until they die, and
    # the board under it black, in layered ghosts. Feeding it 1 / IOR there gives both faces the outside's n.
    ior = N('ShaderNodeMath')
    ior.operation = 'MULTIPLY_ADD'
    ior.inputs[1].default_value = 1 / m['ior'] - m['ior']
    ior.inputs[2].default_value = m['ior']
    nt.links.new(geo.outputs['Backfacing'], ior.inputs[0])
    nt.links.new(ior.outputs[0], fres.inputs['IOR'])
    # frost (tools/look.json): 0 is clear, 1 the frosted look its 'frosted' gives; in between, both its parts in step
    f = m.get('frost', 0.0) if frost is None else frost
    fr = m.get('frosted', {})
    gloss = N('ShaderNodeBsdfGlossy')
    gloss.distribution = 'GGX'
    gloss.inputs['Roughness'].default_value = m['roughness'] + f * (fr.get('roughness', m['roughness']) - m['roughness'])
    # edges (tools/look.json): round rounds the corner between each face and wall, a bevel on the shading normal
    e = m.get('edges', 'none') if edges is None else edges
    if e not in ('none', 'walls', 'round', 'pipe'):
        raise SystemExit(f'edges {e!r}: none, walls, round or pipe')
    ed = m.get('edge', {})
    normal = None
    if e in ('round', 'pipe'):
        bevel = N('ShaderNodeBevel')
        bevel.samples = ed.get('samples', 8)
        bevel.inputs['Radius'].default_value = ed['round'] / 1000          # mm, in the GLB's meters
        normal = bevel.outputs['Normal']
        nt.links.new(normal, fres.inputs['Normal'])
        nt.links.new(normal, gloss.inputs['Normal'])
    clear = N('ShaderNodeBsdfTransparent')
    # one pass through the sheet: two faces, so twice its thickness through the attenuation at a slant of about 60°
    d = 2 * m['thickness'] / m['attenuation_distance']
    tint = [c ** d for c in m['attenuation']] + [1.0]
    clear.inputs['Color'].default_value = tint
    scatter = f * fr.get('scatter', 0.0)
    if scatter > 0:
        # the frosted face scatters a share of the light that would have gone straight through: half on through the
        # sheet (a translucent BSDF, which carries the board's color through blurred) and half back (a diffuse one,
        # which catches the softboxes and shows the sheet as a faint milky veil)
        spread = N('ShaderNodeMixShader')
        spread.inputs[0].default_value = 0.5
        through, back = N('ShaderNodeBsdfTranslucent'), N('ShaderNodeBsdfDiffuse')
        through.inputs['Color'].default_value = tint
        back.inputs['Color'].default_value = tint
        nt.links.new(through.outputs[0], spread.inputs[1])
        nt.links.new(back.outputs[0], spread.inputs[2])
        part = N('ShaderNodeMixShader')
        part.inputs[0].default_value = scatter
        nt.links.new(clear.outputs[0], part.inputs[1])
        nt.links.new(spread.outputs[0], part.inputs[2])
        clear = part
    sheet = N('ShaderNodeMixShader')
    nt.links.new(fres.outputs[0], sheet.inputs[0])
    nt.links.new(clear.outputs[0], sheet.inputs[1])
    nt.links.new(gloss.outputs[0], sheet.inputs[2])
    if e != 'none':
        # the side walls: the faces whose geometric normal (not the shading one, which the bevel tilts) is near the
        # horizontal, a smooth step between 0.3 and 0.6 of its upright part, become glass, tinted as a path along the
        # sheet tints, the way light that runs along it to an edge is
        up = N('ShaderNodeSeparateXYZ')
        nt.links.new(geo.outputs['True Normal'], up.inputs[0])
        mag = N('ShaderNodeMath')
        mag.operation = 'ABSOLUTE'
        nt.links.new(up.outputs['Z'], mag.inputs[0])
        wall = N('ShaderNodeMapRange')
        wall.interpolation_type = 'SMOOTHSTEP'
        wall.inputs['From Min'].default_value, wall.inputs['From Max'].default_value = 0.3, 0.6
        wall.inputs['To Min'].default_value, wall.inputs['To Max'].default_value = 1.0, 0.0
        nt.links.new(mag.outputs[0], wall.inputs['Value'])
        glass = N('ShaderNodeBsdfGlass')
        glass.distribution = 'GGX'
        glass.inputs['Roughness'].default_value = m['roughness']
        glass.inputs['IOR'].default_value = m['ior']
        d = ed.get('path', 50.0) / m['attenuation_distance']
        glass.inputs['Color'].default_value = [c ** d for c in m['attenuation']] + [1.0]
        if normal is not None:
            nt.links.new(normal, glass.inputs['Normal'])
        if e == 'pipe':
            # a ray that has refracted through a wall (a transmission bounce: the thin sheet's are transparent ones)
            # meets a face from inside as glass too, so past the critical angle it is reflected whole, and runs along
            # the sheet between its faces as light does in a real one, until it leaves through a wall or a face
            inside = N('ShaderNodeMath')
            inside.operation = 'GREATER_THAN'
            inside.inputs[1].default_value = 0.5
            nt.links.new(path.outputs['Transmission Depth'], inside.inputs[0])
            back = N('ShaderNodeMath')
            back.operation = 'MULTIPLY'
            nt.links.new(inside.outputs[0], back.inputs[0])
            nt.links.new(geo.outputs['Backfacing'], back.inputs[1])
            # each crossing between the faces tinted as the sheet's thickness tints, not as the wall's whole path
            face = N('ShaderNodeBsdfGlass')
            face.distribution = 'GGX'
            face.inputs['Roughness'].default_value = m['roughness']
            face.inputs['IOR'].default_value = m['ior']
            face.inputs['Color'].default_value = tint
            nt.links.new(normal, face.inputs['Normal'])
            piped = N('ShaderNodeMixShader')
            nt.links.new(back.outputs[0], piped.inputs[0])
            nt.links.new(sheet.outputs[0], piped.inputs[1])
            nt.links.new(face.outputs[0], piped.inputs[2])
            sheet = piped
        walls = N('ShaderNodeMixShader')
        nt.links.new(wall.outputs[0], walls.inputs[0])
        nt.links.new(sheet.outputs[0], walls.inputs[1])
        nt.links.new(glass.outputs[0], walls.inputs[2])
        sheet = walls
    shadow = N('ShaderNodeMixShader')
    nt.links.new(path.outputs['Is Shadow Ray'], shadow.inputs[0])
    nt.links.new(sheet.outputs[0], shadow.inputs[1])
    nt.links.new(N('ShaderNodeBsdfTransparent').outputs[0], shadow.inputs[2])
    nt.links.new(shadow.outputs[0], out.inputs['Surface'])
    if volume is not None:
        nt.links.new(nt.nodes[volume.node.name].outputs[0], out.inputs['Volume'])


def decals(glb):
    """Each decal of decals.json beside the GLB (tools/assemble.py's sticker: a cart's label) laid on its object: the
    image projected flat onto the object's meshes through the box decals.json gives (its origin, u and v, in Blender's
    frame, meters), over a paper finish (tools/look.json's Label paper)."""
    path = os.path.join(os.path.dirname(glb), 'decals.json')
    if not os.path.exists(path):
        return
    paper = LOOK['materials']['Label paper']
    for d in json.load(open(path)):
        o, u, v = Vector(d['origin']), Vector(d['u']), Vector(d['v'])
        mat = bpy.data.materials.new(f"Decal: {os.path.basename(d['image'])}")
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes['Principled BSDF']
        bsdf.inputs['Roughness'].default_value = paper['roughness']
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(glb)), os.path.basename(d['image'])))
        tex.interpolation = 'Cubic'
        nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
        hits = [ob for ob in bpy.data.objects if ob.name.split('.')[0] == d['object']]
        meshes = [m for ob in hits for m in [ob, *ob.children_recursive] if m.type == 'MESH']
        if not meshes:
            raise SystemExit(f"decals.json: no mesh for {d['object']!r}")
        for ob in meshes:
            me = ob.data
            uv = me.uv_layers.new(name='Decal')
            W = ob.matrix_world
            for loop in me.loops:
                p = W @ me.vertices[loop.vertex_index].co - o
                uv.data[loop.index].uv = (p.dot(u) / u.length_squared, p.dot(v) / v.length_squared)
            me.materials.clear()
            me.materials.append(mat)
            for poly in me.polygons:
                poly.material_index = 0
        print(f"decal {os.path.basename(d['image'])} on {d['object']} ({len(meshes)} meshes)")


def setup(o):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    t = time.time()
    bpy.ops.import_scene.gltf(filepath=o['glb'])
    print(f'imported in {time.time() - t:.1f} s')
    decals(o['glb'])
    if o['acrylic'] == 'thin':
        for mat in bpy.data.materials:
            if mat.name.startswith('Acrylic, clear'):
                thin_acrylic(mat, frost=o['frost'], edges=o['edges'])
    cams = json.load(open(o['cameras']))

    # the light: the studio's environment, as tools/assemble.py writes it in three.js's mapping, which is Blender's
    # once its importer has turned y up into z up
    w = bpy.data.worlds.new('Studio')
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    env = nt.nodes.new('ShaderNodeTexEnvironment')
    env.image = bpy.data.images.load(o['studio'])
    bg = nt.nodes['Background']
    nt.links.new(env.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.0

    # the table: a shadow catcher, seen by the camera (for the shadow) and nothing else (--table catcher). As a plain
    # catcher it's a white plane lit by the key, which Cycles lets bounce light and show in reflections: the black
    # plate layer's glossy edge then mirrors a bright table and reads gray, the black Corners and nylon pick up its
    # bounce, and the whole still lifts. Mitsuba and three.js render the machine with no table under it (a dark
    # studio floor), and the stills should agree. --table lit keeps the bounce and the reflections.
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, cams['table']))
    table = bpy.context.object
    table.name = 'Table (shadow catcher)'
    table.is_shadow_catcher = True
    if o['table'] == 'catcher':
        table.visible_diffuse = False
        table.visible_glossy = False
        table.visible_transmission = False
        table.visible_volume_scatter = False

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
    sc.cycles.use_denoising = o['guides'] != 'off'
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.cycles.denoising_input_passes = {'albedo-normal': 'RGB_ALBEDO_NORMAL', 'albedo': 'RGB_ALBEDO', 'none': 'RGB',
                                        'off': 'RGB'}[o['guides']]
    sc.cycles.denoising_prefilter = 'ACCURATE'
    # the light's path to the board: through the top (2 faces), and to the plate's edges through the top and its window
    # edges, ample at these
    sc.cycles.max_bounces = 24
    sc.cycles.diffuse_bounces = 6
    sc.cycles.glossy_bounces = 8
    sc.cycles.transmission_bounces = 16
    sc.cycles.transparent_max_bounces = 32
    sc.cycles.sample_clamp_indirect = 10.0
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.render.film_transparent = True
    if o['tone'] == 'port':
        sc.render.image_settings.file_format = 'OPEN_EXR'
        sc.render.image_settings.color_mode = 'RGBA'
        sc.render.image_settings.color_depth = '32'
    else:
        sc.render.image_settings.file_format = 'PNG'
        sc.render.image_settings.color_mode = 'RGBA'
        sc.render.image_settings.color_depth = '8'
    sc.view_settings.view_transform = 'AgX' if LOOK['light']['tone'] == 'agx' else 'Standard'
    sc.view_settings.look = 'None'
    sc.view_settings.exposure = LOOK['light']['exposure']
    return sc, cams


def camera(sc, s, scale, border=None):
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
    if border:
        x0, y0, x1, y1 = border
        Wr, Hr = sc.render.resolution_x, sc.render.resolution_y
        sc.render.use_border = sc.render.use_crop_to_border = True
        sc.render.border_min_x, sc.render.border_max_x = x0 / Wr, x1 / Wr
        sc.render.border_min_y, sc.render.border_max_y = 1 - y1 / Hr, 1 - y0 / Hr     # Blender's from the bottom
    data.clip_start, data.clip_end = 0.01, 100
    if s['camera'] == 'perspective':
        data.sensor_fit = 'VERTICAL'
        data.angle_y = math.radians(s['fov'])
    else:
        data.type = 'ORTHO'
        data.ortho_scale = 2 * max(s['half'])
    return cam


def write_png(path, rgba8):
    """An RGBA PNG from an H x W x 4 uint8 array, rows from the top."""
    import struct, zlib
    import numpy as np
    H, W = rgba8.shape[:2]
    raw = b''.join(b'\x00' + rgba8[y].tobytes() for y in range(H))

    def chunk(k, d):
        return struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d) & 0xffffffff)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 6, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def tone_port(exr, png, fade=True):
    """The linear EXR (premultiplied, as Cycles writes it) toned by tools/composite.py's AgX, as the Mitsuba and
    three.js stills are, into a straight-alpha PNG, its alpha faded at the frame's edge unless fade is False."""
    import numpy as np
    sys.path.insert(0, HERE)
    import composite
    img = bpy.data.images.load(exr)
    img.colorspace_settings.name = 'Non-Color'
    W, H = img.size
    px = np.empty(W * H * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(H, W, 4)[::-1].astype(np.float64)
    bpy.data.images.remove(img)
    a = np.clip(px[..., 3], 0, 1)
    c = composite.agx(px[..., :3] / np.maximum(a, 1e-6)[..., None], LOOK['light']['exposure'])
    # the shadow catcher's pixels hold the shadow as alpha over black
    c = np.where(a[..., None] > 1e-6, c, 0)
    if fade:
        a = composite.edge_fade(a)
    write_png(png, (np.clip(np.dstack([c, a]), 0, 1) * 255 + 0.5).astype(np.uint8))


def fade_png(png):
    """A PNG Blender wrote (--tone blender) with its alpha faded at the frame's edge, as tone_port fades it."""
    import numpy as np
    sys.path.insert(0, HERE)
    import composite
    img = bpy.data.images.load(png)
    img.colorspace_settings.name = 'Non-Color'
    W, H = img.size
    px = np.empty(W * H * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    px = px.reshape(H, W, 4)[::-1].astype(np.float64)
    px[..., 3] = composite.edge_fade(np.clip(px[..., 3], 0, 1))
    write_png(png, (np.clip(px, 0, 1) * 255 + 0.5).astype(np.uint8))


def main():
    o = args()
    os.makedirs(o['out'], exist_ok=True)
    sc, cams = setup(o)
    times = {}
    for shot in o['shots'].split(','):
        if sc.camera:
            bpy.data.objects.remove(sc.camera)
        camera(sc, cams['shots'][shot], o['scale'],
               [float(v) for v in o['border'].split(',')] if o['border'] else None)
        png = os.path.join(o['out'], f"{o['name']}-{shot}.png")
        sc.render.filepath = png[:-4] + '.exr' if o['tone'] == 'port' else png
        t = time.time()
        bpy.ops.render.render(write_still=True)
        times[shot] = round(time.time() - t, 1)
        if o['tone'] == 'port':
            tone_port(sc.render.filepath, png, o['fade'] != 'no')
            os.remove(sc.render.filepath)
        elif o['fade'] != 'no' and not o['border']:
            fade_png(png)
        print(f"{shot}: {png} in {times[shot]} s, {o['samples']} samples")
    # the cameras the stills were rendered with, beside them, so the tour's points (tools/tours.py) are projected
    # through the very camera that made the picture; a shot not rendered this time keeps the camera it was made with
    kept = os.path.join(o['out'], f"{o['name']}-cameras.json")
    shots = json.load(open(kept))['shots'] if os.path.exists(kept) else {}
    shots.update({k: v for k, v in cams['shots'].items() if k in times})
    json.dump(dict(cams, shots=shots), open(kept, 'w'), indent=1)
    # the times, a shot not rendered this time keeping the time it was rendered in
    tf = os.path.join(o['out'], f"{o['name']}-times.json")
    rec = json.load(open(tf)) if os.path.exists(tf) else {}
    rec.update({'renderer': 'blender', 'version': bpy.app.version_string, 'samples': o['samples'],
                'seconds': dict(rec.get('seconds', {}), **times), 'acrylic': o['acrylic'], 'tone': o['tone'],
                'guides': o['guides'], 'table': o['table'], 'fade': o['fade'],
                'frost': LOOK['materials']['Acrylic, clear'].get('frost', 0.0) if o['frost'] is None else o['frost'],
                'edges': LOOK['materials']['Acrylic, clear'].get('edges', 'none') if o['edges'] is None else o['edges'],
                'glb': os.path.relpath(o['glb'], os.path.dirname(WORK))})
    json.dump(rec, open(tf, 'w'), indent=1)


main()
