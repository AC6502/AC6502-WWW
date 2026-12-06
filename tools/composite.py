"""The last step of a trial render for the renderers with no shadow catcher (Mitsuba, three.js): the machine, rendered
alone on transparent, over its shadow, toned, as an RGBA PNG. Needs numpy and Pillow.

  still(machine, with_table, table, path)
      machine      the machine's render, linear RGBA, alpha its coverage (H x W x 4)
      with_table   the table lit with the machine on it, linear RGB, any size (it's scaled to the machine's)
      table        the table lit alone, linear RGB, the same size as with_table
      The shadow is the light the machine takes off the table, 1 - with_table / table, blurred a little (a shadow has
      no fine detail, and the blur takes off the two renders' grain), as black at tools/look.json's ground
      shadow_strength. The machine's colour is toned by tools/look.json's light tone (AgX, as three.js does it).

  agx(c, exposure)   three.js's AgX: linear sRGB in, display sRGB out
  edge_fade(alpha)   the alpha faded to nothing over the frame's outer margin (tools/look.json's ground edge_fade, a
                     share of the frame's shorter side), so the shadow's faint tail, which runs to the frame's edge,
                     doesn't end there in a hard line on the page. The machine is never there: every shot leaves it at
                     least 4 % of the frame clear on each side (tools/cameras.json's fill)

  composite.py --fade PNG ...   the same fade on finished RGBA stills, in place
"""
import json, os
import numpy as np

LOOK = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'look.json')))


def blur(img, sigma):
    r = max(1, int(3 * sigma))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    img = np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode='edge'), k, 'valid'), 0, img)
    return np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode='edge'), k, 'valid'), 1, img)


def edge_fade(alpha):
    H, W = alpha.shape
    m = LOOK['ground']['edge_fade'] * min(H, W)
    ry = np.clip(np.minimum(np.arange(H) + 0.5, H - np.arange(H) - 0.5) / m, 0, 1)
    rx = np.clip(np.minimum(np.arange(W) + 0.5, W - np.arange(W) - 0.5) / m, 0, 1)
    s = lambda r: r * r * (3 - 2 * r)
    return alpha * s(ry)[:, None] * s(rx)[None, :]


def agx(c, exposure=0.0):
    c = c * (2.0 ** exposure)
    to2020 = np.array([[0.6274, 0.0691, 0.0164], [0.3293, 0.9195, 0.0880], [0.0433, 0.0113, 0.8956]])
    from2020 = np.array([[1.6605, -0.1246, -0.0182], [-0.5876, 1.1329, -0.1006], [-0.0728, -0.0083, 1.1187]])
    inset = np.array([[0.856627153315983, 0.137318972929847, 0.11189821299995],
                      [0.0951212405381588, 0.761241990602591, 0.0767994186031903],
                      [0.0482516061458583, 0.101439036467562, 0.811302368396859]])
    outset = np.array([[1.1271005818144368, -0.1413297634984383, -0.14132976349843826],
                       [-0.11060664309660323, 1.157823702216272, -0.11060664309660294],
                       [-0.016493938717834573, -0.016493938717834257, 1.2519364065950405]])
    lo, hi = -12.47393, 4.026069
    c = c @ to2020 @ inset
    c = np.clip((np.log2(np.maximum(c, 1e-10)) - lo) / (hi - lo), 0, 1)
    x2 = c * c
    x4 = x2 * x2
    c = (-17.86 * x4 * x2 * c + 78.01 * x4 * x2 - 126.7 * x4 * c + 92.06 * x4 - 28.72 * x2 * c + 4.361 * x2
         - 0.1718 * c + 0.002857)
    c = np.power(np.maximum(c @ outset, 0), 2.2) @ from2020
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def still(machine, with_table, table, path):
    from PIL import Image
    H, W = machine.shape[:2]
    la, lb = blur(with_table[..., :3].mean(-1), 2.0), blur(table[..., :3].mean(-1), 2.0)
    shade = np.clip(1 - la / np.maximum(lb, 1e-6), 0, 1)
    shade = np.clip((shade - 0.03) / 0.97, 0, 1) * LOOK['ground']['shadow_strength']    # the last grain off
    if shade.shape != (H, W):
        shade = np.array(Image.fromarray(shade.astype(np.float32), 'F').resize((W, H), Image.BILINEAR), float)
    alpha = np.clip(machine[..., 3], 0, 1)
    colour = agx(machine[..., :3] / np.maximum(alpha, 1e-6)[..., None], LOOK['light']['exposure'])
    # the machine over its shadow (black, alpha shade), then straight alpha out
    out_a = edge_fade(alpha + shade * (1 - alpha))
    out_c = colour * alpha[..., None] / np.maximum(out_a, 1e-6)[..., None]
    img = np.dstack([out_c, out_a])
    Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA').save(path)


if __name__ == '__main__':
    # composite.py MACHINE.f32 W H WITH_TABLE.f32 w h TABLE.f32 OUT.png: raw RGBA float32 renders, rows from the top
    import sys
    a = sys.argv[1:]
    if a and a[0] == '--fade':
        from PIL import Image
        for p in a[1:]:
            px = np.array(Image.open(p).convert('RGBA'), float) / 255
            px[..., 3] = edge_fade(px[..., 3])
            Image.fromarray((px * 255 + 0.5).astype(np.uint8)).save(p)
            print(p)
        sys.exit(0)

    def raw(p, w, h):
        return np.fromfile(p, np.float32).reshape(int(h), int(w), 4).astype(np.float64)
    still(raw(a[0], a[1], a[2]), raw(a[3], a[4], a[5]), raw(a[6], a[4], a[5]), a[7])
