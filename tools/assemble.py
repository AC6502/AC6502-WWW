"""One build as one 3D model, a GLB: what its stills, its tour, its exploded view and any model a visitor turns are all
made from. Needs build123d (repos.use_venv) and KiCad 10.

  assemble(name)    work/assembly/<name>/<name>.glb and its sources.json, from tools/scene.py's Scene of the build;
                    work/assembly/<name>/cameras.json, tools/cameras.json's shots framed on it, and the table's height;
                    work/assembly/studio.hdr, the light tools/look.json describes, which every renderer uses
  variant_glb(name, variant)
                    a variant of the build for one tour close-up (a card lifted out of its slot, or the cards beside
                    it left out), kept in work/assembly/<name>/variants/ and made again only when it's out of date

What goes in, each a named node under the build's root, placed as tools/scene.py places it:
  Boards            each board, as KiCad exports it (kicad-cli pcb export glb), with its parts' models, pads, solder mask
                    and silkscreen, over a copy of the board with the black-mask stackup the board images use
                    (the KiCad repositories' Tools/board-images/render.py); a board scene.json stacks on another (the
                    ACE SD Adapter Top on its Bottom) by STACKED below
  Plate             the plate's layers, from its data (Tools/cad/plate.py), in their colours
  Tops              each board's clear acrylic top, from its data
  Printed parts     the Corners and the parts the plate's data outlines, the video adapter's holder, the parts a top's
                    data calls for in its holes and openings (tools/scene.py's top_printed: the Reset Buttons, and a
                    joystick's Buttons and D-pad in its enclosure's top), an enclosure's base on the table, and a
                    cart's shell: black, but for the parts in the tops, which a user presses and are white
  Video adapters    the pico9918's adapter (the KiCad repository's model) in its holder
  Hardware          every nylon piece and rubber foot tools/hardware.py places, a mesh for each kind used many times
  Enclosure hardware  what holds each enclosure together, as its base's drawing counts it (tools/scene.py's
                    enclosure_hardware)
  Cables            the build's cables (tools/cables.py), as work/cables/ holds them

glTF's frame is y up, in metres: the model's x is the plate's x (to the right), its y is up from the plate's underside,
and its z is towards the front. The table, where the feet stand, is the lowest point. Materials: a board's from KiCad,
the rest from tools/look.json, which also says how KiCad's are made physical (its part models carry only a colour).
"""
import gzip, hashlib, json, math, os, shutil, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repos

HERE = os.path.dirname(os.path.abspath(__file__))
LOOK = json.load(open(os.path.join(HERE, 'look.json')))
CAMERAS = json.load(open(os.path.join(HERE, 'cameras.json')))
# the builds there are to assemble, one for each machine, the one its page shows:
# name -> (repository, plate, build)
BUILDS = {'ACE': ('ACE', 'ACE Single-Board Plate', 'ACE'), 'COB': ('COB', 'COB Multi-Board Plate', 'COB'),
          'DEV': ('DEV', 'DEV Multi-Board Plate', 'DEV'), 'KIM': ('KIM', 'KIM Single-Board Plate', 'KIM Board'),
          'VCS': ('VCS', 'VCS Single-Board Plate', 'VCS Board')}
# a board stacked on another, which the plate's data counts only as a cap on its hardware: name -> (on, rev, gap mm
# between the lower board's top face and the upper board's underside: the M3 x 11 standoff)
STACKED = {('ACE', 'ACE SD Adapter Bottom'): ('ACE SD Adapter Top', '1.1', 11.0)}
# tessellation: the largest distance from the true surface, mm, and the largest angle, radians
DEFLECTION = {'flat': (0.02, 0.25), 'small': (0.01, 0.2), 'model': (0.02, 0.25)}


# ---------------------------------------------------------------------------------------------------------------------
# frames: 4 x 4 matrices, the scene's (x right, y back, z up, mm) and glTF's (x right, y up, z front, m)

def _mat(R=None, t=(0, 0, 0)):
    M = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]
    if R:
        for i in range(3):
            for j in range(3):
                M[i][j] = R[i][j]
    for i in range(3):
        M[i][3] = t[i]
    return M


def _mul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def _rz(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return _mat([[c, -s, 0], [s, c, 0], [0, 0, 1]])


FLIP_X = _mat([[1, 0, 0], [0, -1, 0], [0, 0, -1]])
TO_GLTF = _mat([[1, 0, 0], [0, 0, 1], [0, -1, 0]])        # scene (x, y, z) -> glTF (x, z, -y)
FROM_GLTF = _mat([[1, 0, 0], [0, 0, -1], [0, 1, 0]])


def _trsf(t):
    """An OpenCASCADE gp_Trsf as a matrix."""
    return [[t.Value(i, j) for j in range(1, 5)] for i in range(1, 4)] + [[0, 0, 0, 1]]


def gltf_matrix(T):
    """The node matrix that moves a part, written in glTF's frame from its own scene-frame coordinates (as every part's
    GLB here is), to where T (scene frame, mm) puts it: glTF's column-major list of 16, metres."""
    M = _mul(_mul(TO_GLTF, T), FROM_GLTF)
    for i in range(3):
        M[i][3] /= 1000.0
    return [M[i][j] for j in range(4) for i in range(4)]


# ---------------------------------------------------------------------------------------------------------------------
# parts into GLB files

def _writer(doc, path):
    from OCP.RWGltf import RWGltf_CafWriter
    from OCP.RWMesh import RWMesh_CoordinateSystem
    from OCP.TCollection import TCollection_AsciiString
    from OCP.collections import IndexedDataMap_TCollection_AsciiString_TCollection_AsciiString as Meta
    from OCP.Message import Message_ProgressRange
    w = RWGltf_CafWriter(TCollection_AsciiString(path), True)
    c = w.ChangeCoordinateSystemConverter()
    c.SetInputLengthUnit(0.001)
    c.SetInputCoordinateSystem(RWMesh_CoordinateSystem.RWMesh_CoordinateSystem_Zup)
    c.SetOutputLengthUnit(1.0)
    c.SetOutputCoordinateSystem(RWMesh_CoordinateSystem.RWMesh_CoordinateSystem_glTF)
    if not w.Perform(doc, Meta(), Message_ProgressRange()):
        raise SystemExit(f'{path}: OpenCASCADE could not write it')


def _new_doc():
    from OCP.TDocStd import TDocStd_Document
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.XCAFDoc import XCAFDoc_DocumentTool
    doc = TDocStd_Document(TCollection_ExtendedString('XmlXCAF'))
    return doc, XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())


def _mesh(shape, kind):
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    lin, ang = DEFLECTION[kind]
    BRepMesh_IncrementalMesh(shape, lin, False, ang, True)


def solid_glb(shape, path, name, kind='flat'):
    """A build123d shape, in the scene's frame, as a GLB in glTF's frame; its material is set later."""
    from OCP.TDataStd import TDataStd_Name
    from OCP.TCollection import TCollection_ExtendedString
    doc, st, _ = _new_doc()
    _mesh(shape.wrapped, kind)
    label = st.AddShape(shape.wrapped, False)
    TDataStd_Name.Set_s(label, TCollection_ExtendedString(name))
    _writer(doc, path)


def step_glb(step, path):
    """A STEP model (or gzipped .stpZ), its names and colours kept, as a GLB in glTF's frame."""
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.collections import Sequence_TDF_Label as TDF_LabelSequence
    from OCP.IFSelect import IFSelect_RetDone
    doc, st, _ = _new_doc()
    with tempfile.TemporaryDirectory() as d:
        src = step
        if step.lower().endswith(('.stpz', '.gz')):
            src = os.path.join(d, 'model.step')
            with gzip.open(step, 'rb') as f, open(src, 'wb') as g:
                shutil.copyfileobj(f, g)
        r = STEPCAFControl_Reader()
        r.SetColorMode(True)
        r.SetNameMode(True)
        if r.ReadFile(src) != IFSelect_RetDone or not r.Transfer(doc):
            raise SystemExit(f'{step}: OpenCASCADE could not read it')
    labels = TDF_LabelSequence()
    st.GetFreeShapes(labels)
    for i in range(1, labels.Length() + 1):
        _mesh(st.GetShape_s(labels.Value(i)), 'model')
    _writer(doc, path)


def _stale(out, *inputs):
    if not os.path.exists(out):
        return True
    t = os.path.getmtime(out)
    return any(os.path.getmtime(p) > t for p in inputs if os.path.exists(p))


def board_glb(repo, name, rev, folder):
    """KiCad's GLB of a board with its parts, pads, mask and silkscreen, in its STEP's frame (the sheet's origin, z up
    from its underside), over a copy of the board with the board images' stackup. Made again when the PCB or any
    model in its repository is newer."""
    root = repos.repo_dir(repo)
    src = os.path.join(root, 'Hardware', name, f'Rev {rev}')
    pcb = os.path.join(src, f'{name}.kicad_pcb')
    out = os.path.join(folder, f'{name} {rev}.glb')
    models = [os.path.join(root, 'Models', f) for f in os.listdir(os.path.join(root, 'Models'))]
    if not _stale(out, pcb, *models):
        return out
    sys.path.insert(0, os.path.join(repos.TOOLS, 'board-images'))
    import render as board_images                      # Tools/board-images/render.py: its stackup
    with tempfile.TemporaryDirectory(prefix='glb-') as d:
        h = os.path.join(d, 'Hardware', 'x', 'y')       # deep as the real one, so ${KIPRJMOD}/../../../Models resolves
        os.makedirs(os.path.dirname(h))
        shutil.copytree(src, h, ignore=shutil.ignore_patterns('*-backups', 'production', '*.step'))
        for l in ('Libraries', 'Models', 'CAD'):
            if os.path.exists(os.path.join(root, l)):
                os.symlink(os.path.join(root, l), os.path.join(d, l))
        p = os.path.join(h, f'{name}.kicad_pcb')
        t = open(p, encoding='utf8', errors='surrogateescape', newline='').read()
        open(p, 'w', encoding='utf8', errors='surrogateescape', newline='').write(board_images.with_stackup(t))
        r = subprocess.run([repos.KICAD_CLI, 'pcb', 'export', 'glb', '-f', '--include-pads', '--include-silkscreen',
                            '--include-soldermask', '--subst-models', '--user-origin', '0x0mm', '-o', out, p],
                           capture_output=True, text=True)
        if r.returncode or not os.path.exists(out):
            raise SystemExit(f'{name} Rev {rev}: kicad-cli failed: {r.stderr[-400:]}')
    return out


# ---------------------------------------------------------------------------------------------------------------------
# one GLB from many

def read_glb(path):
    b = open(path, 'rb').read()
    if b[:4] != b'glTF':
        raise SystemExit(f'{path}: not a GLB')
    n = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20 + n])
    rest = 20 + n
    binary = b''
    if rest < len(b):
        m = struct.unpack('<I', b[rest:rest + 4])[0]
        binary = b[rest + 8:rest + 8 + m]
    return j, binary


def _accessor(j, binary, i):
    import numpy as np
    a = j['accessors'][i]
    bv = j['bufferViews'][a['bufferView']]
    dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a['componentType']]
    n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
    size = np.dtype(dt).itemsize
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = bv.get('byteStride') or n * size
    arr = np.ndarray((a['count'], n), dt, buffer=binary, offset=off, strides=(stride, size))
    return arr.copy()


def _hsv(c):
    """(hue in degrees, saturation, value) of a linear colour."""
    r, g, b = c[:3]
    mx, mn = max(c[:3]), min(c[:3])
    d = mx - mn
    if d == 0:
        h = 0.0
    elif mx == r:
        h = 60 * (((g - b) / d) % 6)
    elif mx == g:
        h = 60 * ((b - r) / d + 2)
    else:
        h = 60 * ((r - g) / d + 4)
    return h, (0 if mx == 0 else d / mx), mx


class Model:
    """The GLB being put together: nodes, meshes (each part's primitives merged by material), shared materials."""

    def __init__(self, name):
        self.j = {'asset': {'version': '2.0', 'generator': '6502-WWW tools/assemble.py'}, 'scene': 0,
                  'scenes': [{'name': name, 'nodes': [0]}], 'nodes': [{'name': name, 'children': []}],
                  'meshes': [], 'materials': [], 'accessors': [], 'bufferViews': [], 'buffers': [{'byteLength': 0}]}
        self.bin = bytearray()
        self.mat_index = {}
        self.ext = set()

    # data -----------------------------------------------------------------------------------------------------------
    def _view(self, data, target):
        while len(self.bin) % 4:
            self.bin.append(0)
        self.j['bufferViews'].append({'buffer': 0, 'byteOffset': len(self.bin), 'byteLength': len(data), 'target': target})
        self.bin += data
        return len(self.j['bufferViews']) - 1

    def _acc(self, arr, kind):
        import numpy as np
        if kind == 'index':
            big = arr.max() > 65535
            arr = arr.astype(np.uint32 if big else np.uint16).ravel()
            v = self._view(arr.tobytes(), 34963)
            a = {'bufferView': v, 'componentType': 5125 if big else 5123, 'count': int(arr.size), 'type': 'SCALAR'}
        else:
            arr = np.ascontiguousarray(arr, np.float32)
            v = self._view(arr.tobytes(), 34962)
            a = {'bufferView': v, 'componentType': 5126, 'count': int(arr.shape[0]), 'type': 'VEC3'}
            if kind == 'position':
                a['min'] = [float(x) for x in arr.min(0)]
                a['max'] = [float(x) for x in arr.max(0)]
        self.j['accessors'].append(a)
        return len(self.j['accessors']) - 1

    def material(self, m):
        key = json.dumps(m, sort_keys=True)
        if key not in self.mat_index:
            self.j['materials'].append(m)
            self.mat_index[key] = len(self.j['materials']) - 1
            self.ext.update(m.get('extensions', {}))
        return self.mat_index[key]

    # nodes ----------------------------------------------------------------------------------------------------------
    def node(self, name, parent=0, matrix=None, mesh=None):
        n = {'name': name}
        if matrix is not None and any(abs(a - b) > 1e-12 for a, b in zip(matrix, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1])):
            n['matrix'] = matrix
        if mesh is not None:
            n['mesh'] = mesh
        self.j['nodes'].append(n)
        i = len(self.j['nodes']) - 1
        self.j['nodes'][parent].setdefault('children', []).append(i)
        return i

    def group(self, name, parent=0):
        for i in self.j['nodes'][parent].get('children', []):
            if self.j['nodes'][i]['name'] == name:
                return i
        return self.node(name, parent)

    # parts ----------------------------------------------------------------------------------------------------------
    def load(self, path, material):
        """A part's GLB, its meshes taken in once: material(src material, the node names using it) -> this model's
        material. A handle for place()."""
        import numpy as np
        j, binary = read_glb(path)
        users = {}

        def walk(i, names):
            n = j['nodes'][i]
            nm = n.get('name', '')
            names = names + ([nm] if nm and not nm.startswith('=>') else [])
            if 'mesh' in n:
                for p in j['meshes'][n['mesh']]['primitives']:
                    users.setdefault(p.get('material'), set()).update(names[-2:])
            for c in n.get('children', []):
                walk(c, names)
        for r in j['scenes'][j.get('scene', 0)]['nodes']:
            walk(r, [])
        mats = {k: material(j['materials'][k] if k is not None else {}, users.get(k, set())) for k in users}
        meshes = {}
        for mi, m in enumerate(j['meshes']):
            by = {}
            for p in m['primitives']:
                if p.get('mode', 4) != 4:
                    continue
                pos = _accessor(j, binary, p['attributes']['POSITION'])
                nor = _accessor(j, binary, p['attributes']['NORMAL']) if 'NORMAL' in p['attributes'] else None
                idx = _accessor(j, binary, p['indices']).ravel() if 'indices' in p else np.arange(len(pos))
                if nor is None:                                   # flat normals, as a viewer would make them
                    tri = pos[idx.reshape(-1, 3)]
                    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
                    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-20)
                    pos, nor, idx = tri.reshape(-1, 3), np.repeat(fn, 3, axis=0), np.arange(len(idx))
                by.setdefault(mats[p.get('material')], []).append((pos, nor, idx))
            prims = []
            for mat, chunks in by.items():
                base, P, N, I = 0, [], [], []
                for pos, nor, idx in chunks:
                    P.append(pos)
                    N.append(nor)
                    I.append(idx.astype(np.int64) + base)
                    base += len(pos)
                prims.append({'attributes': {'POSITION': self._acc(np.concatenate(P), 'position'),
                                             'NORMAL': self._acc(np.concatenate(N), 'normal')},
                              'indices': self._acc(np.concatenate(I), 'index'), 'material': mat})
            if prims:
                self.j['meshes'].append({'name': m.get('name', ''), 'primitives': prims})
                meshes[mi] = len(self.j['meshes']) - 1
        return j, meshes

    def place(self, handle, name, parent, T):
        """A copy of a loaded part's nodes under a new node name, moved by T (scene frame, mm)."""
        j, meshes = handle
        top = self.node(name, parent, gltf_matrix(T))

        def copy(i, under):
            n = j['nodes'][i]
            nm = n.get('name', '')
            out = {'name': '' if nm.startswith('=>') else nm}
            for k in ('matrix', 'translation', 'rotation', 'scale'):
                if k in n:
                    out[k] = n[k]
            if n.get('mesh') in meshes:
                out['mesh'] = meshes[n['mesh']]
            self.j['nodes'].append(out)
            k = len(self.j['nodes']) - 1
            self.j['nodes'][under].setdefault('children', []).append(k)
            for c in n.get('children', []):
                copy(c, k)
        for r in j['scenes'][j.get('scene', 0)]['nodes']:
            copy(r, top)
        return top

    def write(self, path):
        self.j['buffers'][0]['byteLength'] = len(self.bin)
        if self.ext:
            self.j['extensionsUsed'] = sorted(self.ext)
        while len(self.bin) % 4:
            self.bin.append(0)
        js = json.dumps(self.j, separators=(',', ':')).encode()
        js += b' ' * (-len(js) % 4)
        total = 12 + 8 + len(js) + 8 + len(self.bin)
        with open(path, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, total))
            f.write(struct.pack('<II', len(js), 0x4E4F534A) + js)
            f.write(struct.pack('<II', len(self.bin), 0x004E4942) + bytes(self.bin))


# ---------------------------------------------------------------------------------------------------------------------
# materials

def look_material(name):
    """A tools/look.json material as glTF's."""
    m = LOOK['materials'][name]
    out = {'name': name, 'pbrMetallicRoughness': {'baseColorFactor': list(m['colour']) + [1.0],
                                                  'metallicFactor': m.get('metallic', 0.0),
                                                  'roughnessFactor': m['roughness']}}
    ext = {}
    if 'transmission' in m:
        ext['KHR_materials_transmission'] = {'transmissionFactor': m['transmission']}
        ext['KHR_materials_ior'] = {'ior': m['ior']}
        ext['KHR_materials_volume'] = {'thicknessFactor': m['thickness'] / 1000.0,
                                       'attenuationColor': m['attenuation'],
                                       'attenuationDistance': m['attenuation_distance'] / 1000.0}
    if 'clearcoat' in m:
        ext['KHR_materials_clearcoat'] = {'clearcoatFactor': m['clearcoat'], 'clearcoatRoughnessFactor': m['clearcoat_roughness']}
    if ext:
        out['extensions'] = ext
    return out


def model_material(m, users):
    """A material from KiCad's GLB or a STEP model, made physical by tools/look.json's kicad rules."""
    K = LOOK['kicad']
    pbr = m.get('pbrMetallicRoughness', {})
    c = list(pbr.get('baseColorFactor', [0.8, 0.8, 0.8, 1.0]))[:3]

    def made(rule, colour=None, name=None):
        return {'name': name or rule.get('name'), 'pbrMetallicRoughness': {
            'baseColorFactor': list(colour or rule['colour']) + [1.0], 'metallicFactor': rule.get('metallic', 0.0),
            'roughnessFactor': rule['roughness']}}
    if 'metallicFactor' in pbr:                         # one of KiCad's own layers
        r = pbr.get('roughnessFactor', 0.5)
        if pbr['metallicFactor'] >= 0.99:
            return made(K['copper'])
        if m.get('alphaMode') == 'BLEND' or abs(r - 0.6) < 0.01:
            return made(K['mask'])
        if abs(r - 0.9) < 0.01:
            return made(K['silk'])
        return made(K['body'], c, K['body']['name'])
    hue, sat, val = _hsv(c)
    metal = K['metal']
    hexc = '#' + ''.join(f'{round(min(1, max(0, v)) ** (1 / 2.2) * 255):02X}' for v in c)
    gold = metal['gold_hue'][0] <= hue <= metal['gold_hue'][1] and sat >= metal['gold_saturation'] and val >= metal['gold_min']
    if gold or (sat < metal['grey_saturation'] and metal['grey_min'] <= val <= metal['grey_max']) or \
            any(w in u for u in users for w in metal['names']):
        return made(metal, c, f'Metal {hexc}')
    return made(K['plastic'], c, f'Plastic {hexc}')


# ---------------------------------------------------------------------------------------------------------------------
# the light

def studio_hdr(path):
    """tools/look.json's softboxes as an equirectangular Radiance HDR, in three.js's mapping: column u, row v from the
    top; the direction (x, y, z) glTF's frame, with u = atan2(z, x) / 2 pi + 0.5 and v = 0.5 - asin(y) / pi.
    Each renderer turns it to its own mapping."""
    import numpy as np
    L = LOOK['light']
    W, H = L['size']
    u = (np.arange(W) + 0.5) / W
    v = (np.arange(H) + 0.5) / H
    phi = (u - 0.5) * 2 * math.pi
    el = (0.5 - v) * math.pi
    P, E = np.meshgrid(phi, el)
    d = np.stack([np.cos(E) * np.cos(P), np.sin(E), np.cos(E) * np.sin(P)], -1)
    img = np.where(d[..., 1:2] >= 0, L['ambient'], L['ground']) * np.ones((H, W, 3))
    for b in L['softboxes']:
        az, al = math.radians(b['azimuth']), math.radians(b['elevation'])
        # the box's centre and its two axes, in glTF's frame: azimuth 0 the front (+z), positive to the right (+x)
        c = np.array([math.cos(al) * math.sin(az), math.sin(al), math.cos(al) * math.cos(az)])
        right = np.array([math.cos(az), 0, -math.sin(az)])
        up = np.cross(c, right)
        x = d @ right
        y = d @ up
        z = d @ c
        hw, hh = math.tan(math.radians(b['size'][0] / 2)), math.tan(math.radians(b['size'][1] / 2))
        sx, sy = x / np.maximum(z, 1e-6), y / np.maximum(z, 1e-6)
        # a softbox's edge falls off over a tenth of its size, as a diffuser's does
        fx = np.clip((hw - np.abs(sx)) / (0.1 * hw), 0, 1)
        fy = np.clip((hh - np.abs(sy)) / (0.1 * hh), 0, 1)
        img += (b['radiance'] * fx * fy * (z > 0))[..., None]
    _write_hdr(path, img.astype(np.float32))


def _write_hdr(path, img):
    import numpy as np
    H, W, _ = img.shape
    m = img.max(-1)
    e = np.where(m > 1e-32, np.ceil(np.log2(np.maximum(m, 1e-32))), -128)
    scale = np.where(m > 1e-32, 256.0 / np.exp2(e), 0)
    rgbe = np.zeros((H, W, 4), np.uint8)
    rgbe[..., :3] = np.clip(img * scale[..., None], 0, 255).astype(np.uint8)
    rgbe[..., 3] = np.where(m > 1e-32, e + 128, 0).astype(np.uint8)
    with open(path, 'wb') as f:
        f.write(b'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n' + f'-Y {H} +X {W}\n'.encode())
        f.write(rgbe.tobytes())


# ---------------------------------------------------------------------------------------------------------------------
# the build

def _corner_name(X, Y, W):
    return 'Corner, ' + ('back' if Y == 0 else 'front') + (' left' if X == 0 else ' right')


def assemble(name, variant=None):
    """The build's GLB, or with variant (tools/scene.py's _varied) a variant of it for a close-up, in its own folder
    (variant_glb). A variant shares the build's parts folder, where each board's KiCad GLB is kept, so none is exported
    twice."""
    import cables as cb, hardware, scene
    from build123d import Pos
    repo, plate, build = BUILDS[name]
    folder = os.path.join(repos.WORK, 'assembly', name)
    parts = os.path.join(folder, 'parts')
    if variant:
        folder = os.path.join(folder, 'variants', variant_slug(variant))
    os.makedirs(parts, exist_ok=True)
    os.makedirs(folder, exist_ok=True)
    sc = scene.load(repo, plate, build, variant)
    M = Model(name)
    look = {n: M.material(look_material(n)) for n in LOOK['materials'] if not n.startswith('_')}
    fixed = lambda n: (lambda m, users: look[n])
    made = lambda m, users: M.material(model_material(m, users))
    log = []

    def solid(group, label, s, mat, kind='flat', file=None):
        p = os.path.join(parts, (file or label) + '.glb')
        solid_glb(s, p, label, kind)
        M.place(M.load(p, fixed(mat)), label, M.group(group), _mat())
        log.append((group, label))

    # the boards, and any board stacked on one; a name used twice (the COB's two Backplanes) is told apart by its place,
    # from the left
    labels = [q.label for q in sc.boards]
    nth = {}
    loaded = {}
    for q in sc.boards:
        T = _trsf(q.trsf())
        p = board_glb(q.repo, q.name, q.rev, parts)
        label = f'{q.label} {q.rev}'
        if labels.count(q.label) > 1:
            nth[q.label] = nth.get(q.label, 0) + 1
            label += f", {['left', 'right'][nth[q.label] - 1] if labels.count(q.label) == 2 else nth[q.label]}"
        if p not in loaded:
            loaded[p] = M.load(p, made)
        M.place(loaded[p], label, M.group('Boards'), T)
        log.append(('Boards', label))
        if (q.repo, q.name) in STACKED:
            up, rev, gap = STACKED[(q.repo, q.name)]
            th = q.thickness
            # the upper board's holes over the lower's (the same places on both PCBs), its underside gap above
            # the lower's top face: its STEP frame's z 0 is its underside
            T2 = _mul(T, _mat(t=(0, 0, th + gap)))
            p = board_glb(q.repo, up, rev, parts)
            M.place(M.load(p, made), f'{up} {rev}', M.group('Boards'), T2)
            log.append(('Boards', f'{up} {rev}'))

    # the plate, the tops, the printed parts
    cols = sc.a['plate'].get('colours', ['white'] * sc.a['plate']['layers'])
    n = len(cols)
    for i, (label, s) in enumerate(sc.plate_layers()):
        where = ' (bottom)' if i == 0 else ' (top)' if i == n - 1 else ''
        solid('Plate', f'Plate layer {i + 1}, {cols[i]}{where}', s, f'Acrylic, {cols[i]}')
    tops = sc.tops()
    names = [label[0].upper() + label[1:] for label, _ in tops]
    seen = {}
    for top, (label, s) in zip(names, tops):
        if names.count(top) > 1:                   # the COB's two Backplanes' tops, from the left
            seen[top] = seen.get(top, 0) + 1
            top += f", {['left', 'right'][seen[top] - 1] if names.count(top) == 2 else seen[top]}"
        solid('Tops', top, s, 'Acrylic, clear')
    W, H = sc.W, sc.H
    corners = [(0, -H), (W, -H), (0, 0), (W, 0)]
    k = 0
    for label, s in sc.printed_parts():
        if label == 'a Corner':
            X, Y = corners[k]
            k += 1
            solid('Printed parts', _corner_name(X, Y, W), s, 'Printed, black', 'small')
        else:
            solid('Printed parts', label, s, 'Printed, black', 'small')
    for label, hold, path, at, deg in sc.video_adapters():
        board, holder = label.split(': the ')
        solid('Printed parts', f'{holder} holder', hold, 'Printed, black', 'small')
        model = os.path.splitext(os.path.basename(path))[0]
        p = os.path.join(parts, model + '.glb')
        if _stale(p, path):
            step_glb(path, p)
        M.place(M.load(p, made), model, M.group('Video adapters'), _mul(_mat(t=at), _rz(deg)))
        log.append(('Video adapters', model))
    for label, s in sc.top_printed_parts():                # pressed by the user, so white (tools/look.json)
        solid('Printed parts', label, s, 'Printed, white', 'small')
    for label, s in sc.enclosure_bases():
        solid('Printed parts', label[0].upper() + label[1:], s, 'Printed, black', 'small')
    for label, s in sc.cart_shells():
        solid('Printed parts', label, s, 'Printed, black', 'small')

    # the hardware: one mesh a kind, placed at every piece; the plate's, which its mounting drawing counts, apart from
    # what holds each enclosure together, which its base's drawing counts
    handles = {}
    for group, placed in (('Hardware', sc.hardware), ('Enclosure hardware', sc.enclosure_hardware())):
        if not placed:
            continue
        hw = M.group(group)
        kinds = {}
        for pc in placed:
            kinds.setdefault(pc.name, []).append(pc)
        for kind, pieces in sorted(kinds.items()):
            spec = hardware.piece(kind)
            if kind not in handles:
                p = os.path.join(parts, spec['model'] + '.glb')
                solid_glb(hardware._solid(spec), p, spec['model'], 'small')
                mat = 'Rubber, black' if spec.get('colour') == 'rubber' else 'Nylon, black'
                handles[kind] = M.load(p, fixed(mat))
            g = M.node(f'{kind} ({len(pieces)})', hw)
            for i, pc in enumerate(pieces, 1):
                T = _mul(_mat(t=(pc.x, -pc.y, pc.z)), _mul(FLIP_X if not pc.up else _mat(), _rz(pc.angle)))
                M.place(handles[kind], f'{kind} {i}: {pc.why}', g, T)
            log.append((group, f'{kind} x {len(pieces)}'))

    # the cables
    cdir = os.path.join(repos.WORK, 'cables')
    for c in cb.cables():
        if not c.get('model') or c['repo'] != repo or c['model']['build'] != build:
            continue
        src = os.path.join(cdir, f"{c['id']}.stpZ")
        if not os.path.exists(src):
            cb.make(c, cdir)
        p = os.path.join(parts, c['id'] + '.glb')
        if _stale(p, src):
            step_glb(src, p)
        M.place(M.load(p, made), c['id'], M.group('Cables'), _mat())
        log.append(('Cables', c['id']))

    out = os.path.join(folder, f'{name}.glb')
    M.write(out)
    studio_hdr(os.path.join(repos.WORK, 'assembly', 'studio.hdr'))
    with open(os.path.join(folder, 'cameras.json'), 'w') as f:
        json.dump(cameras(out, sc.z_table / 1000.0), f, indent=1)
    made = [f'{name}.glb', 'cameras.json']
    if variant:
        with open(os.path.join(folder, 'variant.json'), 'w') as f:
            json.dump(variant, f, indent=1)
        made.append('variant.json')
    repos.record(folder, made, {'made_from': made_from()})
    return out, log


# what a variant's GLB is made from, besides the KiCad repositories: when what one says changes, the variant is made again
MADE_FROM = ('scene.py', 'scene.json', 'assemble.py', 'look.json', 'hardware.py', 'hardware.json', 'cables.json')


def _meaning(path):
    """What a file says, without its notes and comments (repos.meaning)."""
    return repos.meaning(open(path, 'rb').read(), path)


def made_from(at=None):
    """A fingerprint of what MADE_FROM says (_meaning), so that a note, a comment or a file's date changes nothing; with
    at, of the files as they were at that 6502-WWW commit (None if git can't give them)."""
    h = hashlib.sha256()
    for f in MADE_FROM:
        path = os.path.join(HERE, f)
        if at:
            r = subprocess.run(['git', '-C', repos.WWW, 'show', f'{at}:tools/{f}'], capture_output=True)
            if r.returncode:
                return None
            with tempfile.NamedTemporaryFile(suffix=os.path.splitext(f)[1], delete=False) as t:
                t.write(r.stdout)
            try:
                meaning = _meaning(t.name)
            finally:
                os.unlink(t.name)
        else:
            meaning = _meaning(path)
        h.update(f.encode() + b'\0' + meaning + b'\0')
    return h.hexdigest()


def variant_slug(variant):
    """A variant's folder name, from what it changes: 'lift-40-video-card', 'leave-out-clock-card-serial-card-pro'."""
    import re
    bits = []
    for k in sorted(variant):
        v = variant[k]
        if isinstance(v, dict):
            for n in sorted(v):
                bits.append(f'{k}-{v[n]:g}-{n}')
        else:
            bits.append(f"{k}-{'-'.join(sorted(v))}")
    return re.sub(r'[^a-z0-9.]+', '-', '-'.join(bits).lower()).strip('-')


def variant_glb(name, variant):
    """A variant of the build for one close-up (a card lifted, or its neighbours left out: tools/tours.py), kept in
    work/assembly/<name>/variants/<slug>/ so it is made once: made again only when it's missing, older than the build's
    own GLB, when what the tools and data it's made from say has changed (MADE_FROM, by made_from's fingerprint: a
    note, a comment or a file's date isn't a change), or made from other commits of the KiCad repositories. Its path."""
    folder = os.path.join(repos.WORK, 'assembly', name, 'variants', variant_slug(variant))
    out = os.path.join(folder, f'{name}.glb')
    rec = os.path.join(folder, 'sources.json')
    stale = not os.path.exists(out) or not os.path.exists(rec) or _stale(out, os.path.join(repos.WORK, 'assembly', name, f'{name}.glb'))
    if not stale:
        kept = json.load(open(rec))
        now_print = made_from()
        if 'made_from' in kept:
            stale = kept['made_from'] != now_print
        else:
            # made before the fingerprint: judged by the fingerprint of the files at the 6502-WWW commit it was made
            # from (when that tree was clean), and if that matches it takes the fingerprint, so a variant isn't made
            # again only to record one
            www = kept['from'].get('6502-WWW', {})
            stale = www.get('changed', True) or made_from(www.get('commit')) != now_print
            if not stale:
                kept['made_from'] = now_print
                with open(rec, 'w') as f:
                    json.dump(kept, f, indent=1)
                    f.write('\n')
    if not stale:
        stale = bool(repos.models_changed(json.load(open(rec))['from']))
    if stale:
        assemble(name, variant)
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the cameras

def bounds(path):
    """The model's box in glTF's frame, metres: (lo, hi), from each mesh's box moved by its node."""
    import numpy as np
    j, _ = read_glb(path)

    def local(n):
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
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)

    def walk(i, P):
        nonlocal lo, hi
        n = j['nodes'][i]
        M = P @ local(n)
        if 'mesh' in n:
            for p in j['meshes'][n['mesh']]['primitives']:
                a = j['accessors'][p['attributes']['POSITION']]
                c = np.array([[x, y, z, 1] for x in (a['min'][0], a['max'][0]) for y in (a['min'][1], a['max'][1])
                              for z in (a['min'][2], a['max'][2])]) @ M.T
                lo, hi = np.minimum(lo, c[:, :3].min(0)), np.maximum(hi, c[:, :3].max(0))
        for c in n.get('children', []):
            walk(c, M)
    for r in j['scenes'][0]['nodes']:
        walk(r, np.eye(4))
    return lo, hi


def frame(corners, s):
    """A perspective shot of tools/cameras.json framed on points (glTF's frame, metres): the camera looks from the shot's
    direction and moves in and across until the points, seen from there, fill the shot's share of the frame along its
    tighter side, centred. Its position, target and up, and its vertical field of view in degrees."""
    import numpy as np
    corners = np.asarray(corners, float)
    lo, hi = corners.min(0), corners.max(0)
    W, H = s['size']
    az, el = math.radians(s['azimuth']), math.radians(s['elevation'])
    d = np.array([math.cos(el) * math.sin(az), math.sin(el), math.cos(el) * math.cos(az)])
    ty = math.tan(math.radians(s['fov']) / 2) * s['fill']
    tx = ty * W / H
    target, D = (lo + hi) / 2, np.linalg.norm(hi - lo) * 2
    for _ in range(60):                       # move in and across until the points fill the frame, centred
        pos = target + d * D
        f = (target - pos) / np.linalg.norm(target - pos)
        r = np.cross(f, [0, 1, 0])
        r /= np.linalg.norm(r)
        u = np.cross(r, f)
        v = corners - pos
        depth = v @ f
        x, y = (v @ r) / depth, (v @ u) / depth
        cx, cy = (x.max() + x.min()) / 2, (y.max() + y.min()) / 2
        target = target + (cx * r + cy * u) * D
        k = max((x.max() - x.min()) / 2 / tx, (y.max() - y.min()) / 2 / ty)
        D *= 1 + (k - 1) * 0.7
    return {'size': [W, H], 'camera': 'perspective', 'position': pos.tolist(), 'target': target.tolist(),
            'up': [0, 1, 0], 'fov': s['fov']}


def cameras(path, table=None):
    """tools/cameras.json's shots framed on the model: each a camera in glTF's frame (metres), its position, target and
    up; a perspective camera's vertical field of view in degrees, or an orthographic one's half width and height. A
    perspective camera is framed on the corners of the model's box (frame above); an orthographic one looks straight
    down on the box's plan, filling the shot's share of the frame the same way. A shot framed on something smaller than
    the build (the close-ups, "on": "stop", which tools/tours.py frames on each tour stop's parts) isn't framed here.
    table: the height the rubber feet stand at (the scene's), where the renderers put the shadow catcher; the model's
    lowest point when not given (a part's legs may reach under an enclosure's base)."""
    import numpy as np
    lo, hi = bounds(path)
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    centre = (lo + hi) / 2
    out = {'table': float(lo[1] if table is None else table), 'bounds': [lo.tolist(), hi.tolist()], 'shots': {}}
    for name, s in CAMERAS['shots'].items():
        if name.startswith('_') or s.get('on'):
            continue
        W, H = s['size']
        aspect = W / H
        if s['camera'] == 'perspective':
            out['shots'][name] = frame(corners, s)
        else:
            hx, hz = (hi[0] - lo[0]) / 2, (hi[2] - lo[2]) / 2
            h = max(hz / s['fill'], hx / s['fill'] / aspect)
            out['shots'][name] = {'size': [W, H], 'camera': 'orthographic',
                                  'position': [centre[0], hi[1] + 1.0, centre[2]], 'target': [centre[0], lo[1], centre[2]],
                                  'up': [0, 0, -1], 'half': [h * aspect, h]}
    return out


def write_cameras(name):
    """work/assembly/<name>/cameras.json again from its GLB, for a changed tools/cameras.json."""
    folder = os.path.join(repos.WORK, 'assembly', name)
    old = os.path.join(folder, 'cameras.json')
    table = json.load(open(old))['table'] if os.path.exists(old) else None
    with open(old, 'w') as f:
        json.dump(cameras(os.path.join(folder, f'{name}.glb'), table), f, indent=1)
