#!/usr/bin/env python3
"""Fits tights, a skirt, and a tank top to the baked woman and packs them for play/web/wardrobe.html.

Usage: python3 wardrobe.py [F_BIN] [OUT]   (needs numpy and scipy, not Blender)

Every garment is cut from the body in f.bin, so rerun this after rebaking her. The tights are one
grid of columns and rows from waist to toe, which keeps knit columns vertical and lets runs travel
down the leg. Coordinates are those of f.bin: metres, Y up, facing -Z, origin 0.9 above the floor.
"""
import sys
from pathlib import Path
import numpy as np
from scipy.interpolate import RegularGridInterpolator
from scipy.spatial import ConvexHull, cKDTree

HERE = Path(__file__).resolve().parent
WEB = HERE.parents[2] / 'play/web'
OUTER, INNER = 30, 12             # Leg columns on the outside, and along the gusset between the legs.
COLS = OUTER + INNER
JOIN, LEG_TOP = -.030, -.115      # Heights where the legs meet, and where they are plain tubes.
WAIST = .095
ANKLE = -.775
PIVOT = np.array([-.800, -.040])  # (y, z) in front of the ankle; sections swing around it at the heel.
GAP = .0022


def load(path):
    raw = path.read_bytes()
    n, k = np.frombuffer(raw, '<u4', 2)
    v = np.frombuffer(raw, 'u1', n * 28, 8).reshape(-1, 28)
    p = v[:, :24].copy().view('<f4').astype(float)
    tris = np.frombuffer(raw, '<u4', k, 8 + n * 28).reshape(-1, 3).astype(int)
    body = int(np.load(HERE / 'vit.npz')['F'].max()) + 1
    return p[:, :3], p[:, 3:], v[:, 24].astype(int), tris, body


def components(tris, n):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    a, b = np.r_[tris[:, 0], tris[:, 1]], np.r_[tris[:, 1], tris[:, 2]]
    return connected_components(coo_matrix((np.ones(len(a)), (a, b)), (n, n)))[1]


def normals(p, t):
    n = np.zeros_like(p)
    f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    for k in range(3):
        np.add.at(n, t[:, k], f)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def edges(t):
    return np.unique(np.sort(np.r_[t[:, :2], t[:, 1:], t[:, ::2]], axis=1), axis=0)


def hull(points):
    """Counter-clockwise convex outline, resampled finely."""
    q = points[ConvexHull(points).vertices]
    q = np.r_[q, q[:1]]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    at = np.linspace(0, s[-1], 721)[:-1]
    return np.stack([np.interp(at, s, q[:, k]) for k in (0, 1)], 1)


def ring(points, side, count=COLS, grow=0):
    """Even samples around a section given as (x, back). They run outward from the inner front."""
    q = hull(points * [side, 1])
    c = q.mean(0)
    q = q + grow * (q - c) / np.linalg.norm(q - c, axis=1, keepdims=True)
    # The gusset columns are centred on the inside of the leg.
    a = np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0])
    first = np.argmin(np.abs(np.exp(1j * a) - np.exp(-1j * np.pi * OUTER / count)))
    q = np.roll(q, -first, 0)[(np.arange(count) * len(q)) // count]
    return q * [side, 1]


def section(p, t, height):
    """Points where a level field crosses zero; `height` holds one value per vertex."""
    e = edges(t)
    d0, d1 = height[e[:, 0]], height[e[:, 1]]
    e, k = e[d0 * d1 < 0], (d0 / (d0 - d1 + 1e-15))[d0 * d1 < 0]
    return p[e[:, 0]] + (p[e[:, 1]] - p[e[:, 0]]) * k[:, None]


class Body:
    """Skin and underwear as one obstacle, without the arms."""
    def __init__(self, p, n, t):
        x, y = np.abs(p[:, 0]), p[:, 1]
        keep = (x < .205) | (y < -.3)
        t = t[keep[t].all(1)]
        ids, self.t = np.unique(t, return_inverse=True)
        self.t = self.t.reshape(-1, 3)
        self.p, self.n = p[ids], n[ids]
        self.tree = cKDTree(self.p)

    def push(self, q, gap):
        """Moves points that are closer than `gap` to the surface straight out."""
        _, i = self.tree.query(q, 4)
        d = np.einsum('ijk,ijk->ij', q[:, None] - self.p[i], self.n[i]).min(1)
        return q + self.n[i[:, 0]] * np.maximum(gap - d, 0)[:, None]


def leg_rings(body, side):
    """Sections of one leg from thigh to toe."""
    t = body.t[(body.p[body.t][:, :, 0] * side).min(1) > 0]
    p = body.p
    rings = []
    for y in np.linspace(LEG_TOP, ANKLE, 52):
        s = section(p, t, p[:, 1] - y)
        r = ring(s[:, [0, 2]], side)
        rings.append(np.c_[r[:, 0], np.full(COLS, y), r[:, 1]])
    low = t[p[t][:, :, 1].max(1) < -.6]
    y0, z0 = PIVOT
    # Ease from the plane at the ankle to the one through the pivot while turning to the instep.
    for a in np.linspace(0, np.pi / 2, 12)[1:]:
        up, back = np.cos(a), np.sin(a)
        drop = (ANKLE - y0) * (1 - a / (np.pi / 2))
        field = (p[:, 1] - y0 - drop) * up + (p[:, 2] - z0) * back
        s = section(p, low, field)
        r = (s[:, 2] - z0) * up - (s[:, 1] - y0 - drop) * back
        s, r = s[r > 0], r[r > 0]
        q = ring(np.c_[s[:, 0], r], side)
        rings.append(np.c_[q[:, 0], y0 + drop - q[:, 1] * back, z0 + q[:, 1] * up])
    foot = p[np.unique(low)]
    tip = foot[:, 2].min()
    for z in np.linspace(z0, tip - .001, 11)[1:]:
        # Everything ahead of the section counts, so the toe closes smoothly over the toes.
        near = max(z, tip + .012)
        ahead = np.r_[section(p, low, p[:, 2] - near), foot[foot[:, 2] < near]]
        q = ring(np.c_[ahead[:, 0], -ahead[:, 1]], side, grow=.0042 * min((z0 - z) / .05, 1))
        rings.append(np.c_[q[:, 0], -q[:, 1], np.full(COLS, z)])
    last = rings[-1]
    c = last.mean(0)
    rings.append(c + (last - c) * .6 + [0, 0, -.004])
    return rings


def tights(body):
    """Points, triangles, and knit coordinates. Seam vertices are doubled so the knit can wrap."""
    p, ids = [], {}

    def add(key, at):
        ids[key] = len(p)
        p.append(at)

    # Waist to legs: one ring of 2 * OUTER columns, front centre at 0.
    levels = np.linspace(WAIST, JOIN, 11)
    for r, y in enumerate(levels):
        s = section(body.p, body.t, body.p[:, 1] - y)
        q = hull(s[:, [0, 2]])
        front = np.argmin(np.where(q[:, 1] < q[:, 1].mean(), np.abs(q[:, 0]), 9))
        q = np.roll(q, -front, 0)[(np.arange(2 * OUTER) * len(q)) // (2 * OUTER)]
        q[[0, OUTER], 0] = 0
        for c in range(2 * OUTER):
            add(('t', r, c), np.array([q[c, 0], y, q[c, 1]]))
    last = len(levels) - 1
    front, back = p[ids['t', last, 0]], p[ids['t', last, OUTER]]
    for k in range(1, INNER):
        a = np.pi * k / INNER
        mid = (front + back) / 2
        add(('g', k), mid + (back - mid) * -np.cos(a) + [0, -.034 * np.sin(a) ** .7, 0])

    def top(side, c):
        if c <= OUTER:
            return ('t', last, c if side > 0 else (2 * OUTER - c) % (2 * OUTER))
        return ('g', COLS - c)

    faces = []   # Quads of (key, column, row) corners in outward winding.
    n_top = 5
    for side in (1, -1):
        rings = leg_rings(body, side)
        head = np.array([p[ids[top(side, c)]] for c in range(COLS)])
        blend = [head + (rings[0] - head) * k / n_top for k in range(1, n_top)]
        rings = blend + rings
        for r, q in enumerate(rings):
            for c in range(COLS):
                add((side, r, c), q[c])
        add((side, 'toe'), rings[-1].mean(0) + [0, 0, -.004])

        def key(r, c):
            return top(side, c % COLS) if r < 0 else (side, r, c % COLS)
        for r in range(-1, len(rings) - 1):
            for c in range(COLS):
                q = [(key(r, c), c, r), (key(r, c + 1), c + 1, r), (key(r + 1, c + 1), c + 1, r + 1), (key(r + 1, c), c, r + 1)]
                faces.append((q if side < 0 else q[::-1], side))
        end = len(rings) - 1
        for c in range(COLS):
            q = [(key(end, c), c, end), (key(end, c + 1), c + 1, end), ((side, 'toe'), c + .5, end + 1)]
            faces.append((q if side < 0 else q[::-1], side))
    for r in range(last):
        for c in range(2 * OUTER):
            d = (c + 1) % (2 * OUTER)
            q = [(('t', r, c), c, r - last - 1), (('t', r, d), c + 1, r - last - 1), (('t', r + 1, d), c + 1, r - last), (('t', r + 1, c), c, r - last)]
            faces.append((q[::-1], 0))
    p = np.array(p)
    vert, uv, tri, made = [], [], [], {}
    for q, part in faces:
        out = []
        for name, u, v in q:
            k = (name, part, u, v)
            if k not in made:
                made[k] = len(vert)
                vert.append(ids[name])
                uv.append((u, v))
            out.append(made[k])
        # Alternate the diagonal so the sheet does not pull to one side.
        if len(out) == 3:
            tri.append(out)
        elif int(q[0][1] + q[0][2]) % 2:
            tri += [[out[0], out[1], out[2]], [out[0], out[2], out[3]]]
        else:
            tri += [[out[1], out[2], out[3]], [out[1], out[3], out[0]]]
    vert, tri = np.array(vert), np.array(tri)[:, ::-1]
    t = vert[tri]
    e = edges(t)
    i, j = np.r_[e, e[:, ::-1]].T
    count = np.bincount(i, minlength=len(p))[:, None]
    fixed = p[:, 1] > WAIST - 1e-6
    # Tension evens out the mesh where the legs join; elsewhere it only takes off the corners.
    soft = np.clip(1 - np.abs(p[:, 1] + .07) / .08, 0, 1)[:, None] * .35 + .25
    for step in range(60):
        near = np.zeros_like(p)
        np.add.at(near, i, p[j])
        q = p + (near / count - p) * soft
        q[fixed] = p[fixed]
        # The toe rings are already convex; pushing them would press the knit between the toes.
        toe = (np.clip((PIVOT[1] - q[:, 2]) / .05, 0, 1) * (q[:, 1] < -.8))[:, None]
        p = toe * p + (1 - toe) * body.push(q, np.where(q[:, 1] > -.06, GAP + .0014, GAP))
    return p[vert], tri, np.array(uv, float)


def skirt(body):
    """Flared tube hung from the waist to the middle of the thigh."""
    cols, rows, top, length = 84, 25, .100, .375
    s = section(body.p, body.t, body.p[:, 1] - top)
    q = hull(s[:, [0, 2]])
    q = np.roll(q, -np.argmin(np.where(q[:, 1] < q[:, 1].mean(), np.abs(q[:, 0]), 9)), 0)[(np.arange(cols) * len(q)) // cols]
    hip = hull(np.concatenate([section(body.p, body.t, body.p[:, 1] - y) for y in np.linspace(top, -.1, 12)])[:, [0, 2]])
    c = hip.mean(0)
    a = np.unwrap(np.arctan2(*(hip - c).T))
    if a[-1] < a[0]:
        a, hip = a[::-1], hip[::-1]
    grid = []
    for r in range(rows):
        k = r / (rows - 1)
        at = np.arctan2(*(q - c).T)
        at = a[0] + (at - a[0]) % (2 * np.pi)
        wide = np.stack([np.interp(at, np.r_[a, a[0] + 2 * np.pi], np.r_[hip[:, x], hip[:1, x]]) for x in (0, 1)], 1)
        mix = np.clip(k * length / .13, 0, 1)
        mix = mix * mix * (3 - 2 * mix)
        out = q + (wide - q) * mix
        d = (out - c) / np.linalg.norm(out - c, axis=1, keepdims=True)
        out = out + d * (.009 + .055 * k)
        grid.append(np.c_[out[:, 0], np.full(cols, top - k * length), out[:, 1]])
    p = np.array(grid)
    p = np.concatenate((p, p[:, :1]), 1).reshape(-1, 3)
    w = cols + 1
    r, k = np.meshgrid(np.arange(rows - 1), np.arange(cols), indexing='ij')
    i = (r * w + k).ravel()
    odd = ((r + k) % 2 == 1).ravel()
    t = np.r_[np.c_[i, i + w, i + w + 1][odd], np.c_[i, i + w + 1, i + 1][odd], np.c_[i, i + w, i + 1][~odd], np.c_[i + w, i + w + 1, i + 1][~odd]]
    uv = np.stack(np.meshgrid(np.arange(w), np.arange(rows)), -1).reshape(-1, 2).astype(float)
    return outward(p, t), uv


def outward(p, t):
    """Flips a closed tube so its triangles face away from its axis."""
    f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    away = p[t].mean(1) - [0, 0, p[:, 2].mean()]
    return p, t if (f * away * [1, 0, 1]).sum() > 0 else t[:, ::-1]


def clip(p, t, d):
    """Keeps the part of the mesh where `d` is negative, cutting triangles on the line."""
    p, out, cut = list(p), [], {}

    def split(a, b):
        k = (min(a, b), max(a, b))
        if k not in cut:
            cut[k] = len(p)
            p.append(p[a] + (p[b] - p[a]) * (d[a] / (d[a] - d[b])))
        return cut[k]
    for f in t:
        keep = d[f] < 0
        if keep.all():
            out.append(list(f))
        elif keep.any():
            k = int(np.argmax(keep if keep.sum() == 1 else ~keep))
            a, b, c = np.roll(f, -k)
            x, y = split(a, b), split(a, c)
            out += [[a, x, y]] if keep.sum() == 1 else [[x, b, c], [x, c, y]]
    ids, t = np.unique(np.array(out), return_inverse=True)
    return np.array(p)[ids], t.reshape(-1, 3)


def tank(body_p, body_t, obstacle):
    """Fitted tank top, stretched between the outermost points of each cross-section of the torso."""
    x, y = np.abs(body_p[:, 0]), body_p[:, 1]
    keep = (y > .04) & (y < .64) & (x < np.interp(y, [.10, .20, .36, .40], [.2, .165, .165, .175]))
    t = body_t[keep[body_t].all(1)]
    lab = components(t, len(body_p))
    t = t[lab[t[:, 0]] == np.bincount(lab[t[:, 0]]).argmax()]
    ids, t = np.unique(t, return_inverse=True)
    p, t = body_p[ids], t.reshape(-1, 3)
    # Reach of the torso from its axis, by height and direction.
    levels, turns = np.linspace(.04, .52, 97), np.linspace(-np.pi, np.pi, 181)
    axis = np.array([0, .035])
    rays = np.stack([np.sin(turns), np.cos(turns)], 1)
    reach = []
    for h in levels:
        s = section(obstacle.p, obstacle.t, obstacle.p[:, 1] - h)[:, [0, 2]] - axis
        s = s[np.abs(s[:, 0]) < np.interp(h, [.10, .20], [.2, .155])]
        support = (s @ rays.T).max(0)
        reach.append((support / np.maximum(rays @ rays.T, 1e-6)).min(1))
    raw = np.array(reach)
    reach = raw.copy()
    for _ in range(40):   # Tension along the height, never inside the body.
        reach[1:-1] = np.maximum(raw[1:-1], (reach[2:] + reach[:-2]) / 2)
    d = p[:, [0, 2]] - axis
    a = np.arctan2(d[:, 0], d[:, 1])
    out = RegularGridInterpolator((levels, turns), reach)(np.c_[np.clip(p[:, 1], levels[0], levels[-1]), a]) + .0060
    shell = p.copy()
    shell[:, [0, 2]] = axis + out[:, None] * np.stack([np.sin(a), np.cos(a)], 1)
    k = np.clip((p[:, 1] - .43) / .07, 0, 1)[:, None]
    k = k * k * (3 - 2 * k)
    e = edges(t)
    i, j = np.r_[e, e[:, ::-1]].T
    count = np.maximum(np.bincount(i, minlength=len(p)), 1)[:, None]
    for _ in range(30):   # Shoulders: skin offset, evened out.
        near = np.zeros_like(p)
        np.add.at(near, i, p[j])
        p = obstacle.push(p + (near / count - p) * .5, .0060)
    p = shell + (p - shell) * k
    ax = lambda q: np.abs(q[:, 0])
    p, t = clip(p, t, .070 - p[:, 1])
    arm = lambda q: ax(q) - (.128 + .055 * np.clip((.47 - q[:, 1]) / .11, 0, 1) ** 1.6 + np.where(q[:, 1] < .37, 1, 0))
    p, t = clip(p, t, arm(p))
    low = lambda q: np.interp(q[:, 2], [-.02, .09], [.435, .50]) + 6.5 * np.maximum(ax(q) - .01, 0) ** 1.6
    p, t = clip(p, t, p[:, 1] - low(p))
    return p, t


def pack(out, meshes):
    """Per mesh: vertex and index counts, then position, normal, and knit coordinate, then indices."""
    with out.open('wb') as f:
        for p, t, uv in meshes:
            np.array([len(p), t.size], '<u4').tofile(f)
            # Doubled seam vertices share one normal.
            _, first, same = np.unique(p.round(6), axis=0, return_index=True, return_inverse=True)
            n = normals(p[first], same.reshape(-1)[t])[same.reshape(-1)]
            np.c_[p, n, uv].astype('<f4').tofile(f)
            t.astype('<u4').tofile(f)


def main(src, out):
    p, n, red, tris, count = load(src)
    skin = tris[(tris < count).all(1)]
    cloth = tris[(tris >= count).all(1)]
    lab = components(cloth, len(p))
    # Layers over the skin are the underwear pieces; hair, brows, and lashes sit above the chin.
    high = np.full(lab.max() + 1, -9.)
    np.maximum.at(high, lab, p[:, 1])
    # Their rolled bindings are darker and too thin to drape over, so only the panels count.
    under = cloth[(high[lab[cloth[:, 0]]] < .6) & (red[cloth[:, 0]] > 30)]
    body = Body(p, n, np.r_[skin, under])
    a, b = tights(body), skirt(body)
    top = tank(p[:count], skin, body)
    meshes = [a, (*b[0], b[1]), (*top, np.zeros((len(top[0]), 2)))]
    for name, (q, t, uv) in zip(('tights', 'skirt', 'tank'), meshes):
        assert np.isfinite(q).all() and t.max() < len(q)
        e = edges(t)
        length = np.linalg.norm(q[e[:, 0]] - q[e[:, 1]], axis=1)
        d, i = body.tree.query(q)
        # The simulation takes the tights' normals as the way out of the body.
        assert (np.einsum('ij,ij->i', normals(q, t), body.n[i]) > 0).mean() > .9, name + ' is inside out'
        depth = np.einsum('ij,ij->i', q - body.p[i], body.n[i])
        print(f'{name}: {len(np.unique(q.round(6), axis=0))} points, {len(t)} triangles, edges {length.min()*1000:.1f}..{length.max()*1000:.1f} mm, closest {depth.min()*1000:.1f} mm')
    pack(out, meshes)


if __name__ == '__main__':
    args = [Path(a) for a in sys.argv[1:]]
    main(args[0] if args else WEB / 'f.bin', args[1] if len(args) > 1 else WEB / 'wardrobe.bin')
