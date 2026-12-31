#!/usr/bin/env python3
"""Cuts the clothes of the character creator for both bodies and packs them for play/web.

Usage: python3 styles.py [f|m ...]   (needs numpy, scipy, scikit-image, and pymeshlab, not Blender)

Writes play/web/clothes_f.bin and clothes_m.bin from f.bin and m.bin, so rerun it after rebaking.
Trousers are a grid of columns and rows from waist to hem, laid around the legs with room to hang.
Tops are cut from a smooth shell around the torso and arms and meshed evenly. Lengths past the
floor or the wrist are meant: the simulation gathers them into folds. Coordinates are those of
f.bin: metres, Y up, facing -Z, origin 0.9 above the floor.

The drapes start as sewn. Run play/web/bake_clothes.cjs afterwards: it lets the simulation settle
every garment on the body and records the result, so characters appear already dressed.

File: u32 length of a JSON header, the header, then the arrays it lists by byte offset.
"""
import json
import sys
import numpy as np
import pymeshlab
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes
import sourced as S
import wardrobe as W

SOLE = .026                 # How much shoes raise the body.
FLOOR = -.898
SHOULDER, WRIST = np.array([.160, .470, .062]), np.array([.268, .035, .018])   # Arm axis on +x.
FABRICS = {'denim': 0, 'cotton': 1, 'fleece': 2, 'twill': 3}


def smooth(lo, hi, x):
    return W.fade(lo, hi, np.asarray(x, float))[..., 0] if np.ndim(x) == 1 else float(W.fade(lo, hi, np.array([x]))[0, 0])


def even(p, t, size, rounds=8):
    """Remeshes a surface with triangles of one size, keeping its borders."""
    ms = pymeshlab.MeshSet(verbose=False)
    ms.add_mesh(pymeshlab.Mesh(p, t))
    ms.meshing_isotropic_explicit_remeshing(iterations=rounds, targetlen=pymeshlab.PureValue(size), featuredeg=60, checksurfdist=False)
    m = ms.current_mesh()
    p, t = m.vertex_matrix(), m.face_matrix().astype(int)
    # Join points that ended up in one place.
    a, b = W.edges(t).T
    near = np.linalg.norm(p[a] - p[b], axis=1) < size * .2
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    t = connected_components(coo_matrix((np.ones(near.sum()), (a[near], b[near])), (len(p), len(p))))[1][t]
    first = np.zeros(t.max() + 1, int)
    first[t.ravel()] = m.face_matrix().ravel()
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    ids, t = np.unique(t, return_inverse=True)
    return p[first[ids]].copy(), t.reshape(-1, 3)


def biggest(p, t):
    lab = W.components(t, len(p))
    t = t[lab[t[:, 0]] == np.bincount(lab[t[:, 0]]).argmax()]
    ids, t = np.unique(t, return_inverse=True)
    return p[ids], t.reshape(-1, 3), ids


class Figure:
    """One body: its skin, underwear, and which vertices belong to the arms."""
    def __init__(self, sex):
        self.p, self.n, red, tris, self.count = W.load(W.WEB / f'{sex}.bin')
        self.sex = sex
        self.skin = tris[(tris < self.count).all(1)]
        self.arm = np.zeros(len(self.p))
        self.arm[:self.count] = W.arm_weights(self.p[:self.count], self.skin)
        cloth = tris[(tris >= self.count).all(1)]
        lab = W.components(cloth, len(self.p))
        high = np.full(lab.max() + 1, -9.)
        np.maximum.at(high, lab, self.p[:, 1])
        self.under = np.zeros(len(self.p), bool)
        self.under[np.unique(cloth)] = True
        self.under &= high[lab] < .62
        # His shorts are loose and always covered, so they would only widen the clothes.
        panels = cloth[self.under[cloth[:, 0]] & (red[cloth[:, 0]] > 25) & (sex == 'f')]
        self.fields = None
        # Skin and underwear together are what clothes must clear.
        self.body = W.Body(self.p, self.n, np.r_[self.skin[(self.arm[self.skin] < .5).all(1)], panels])
        self.body.sides = {k: self.body.t[(self.body.p[self.body.t][:, :, 0] * k).min(1) > 0] for k in (1, -1)}

    def shell(self):
        """Distance to the skin and to the arms alone, on a grid shared by all tops."""
        if self.fields is None:
            P, N = self.p[:self.count], self.n[:self.count]
            lo, cell = np.array([-.40, -.18, -.24]), .008
            q = np.stack(np.meshgrid(*[np.arange(a, b, cell) for a, b in zip(lo, (.40, .66, .32))], indexing='ij'), -1)
            grid = q.shape[:3]
            q = q.reshape(-1, 3)

            def distance(keep):
                p, n = P[keep], N[keep]
                d, i = cKDTree(p).query(q, 3, workers=-1)
                s = np.einsum('ijk,ijk->ij', q[:, None] - p[i], n[i]).mean(1)
                return np.where(np.abs(s) < d[:, 0], s, np.sign(s) * d[:, 0])
            self.fields = lo, cell, grid, q, distance(P[:, 1] < .68), distance(self.arm[:self.count] > .5)
        return self.fields

    def proxy(self):
        """Coarse closed skin that the clothes collide with."""
        q = self.p[:self.count]
        low = (q[:, 1] < .70) & ((self.arm[:self.count] < .5) | (along(q) < 1.12))   # No fingers.
        p, t, ids = biggest(self.p[:self.count], self.skin[low[self.skin].all(1)])
        q, t = even(p, t, .017, 6)
        n = W.normals(q, t)
        # Room for underwear, and for shoes around the feet.
        d, i = self.body.tree.query(q)
        near = d < .012
        depth = np.einsum('ij,ij->i', q - self.body.p[i], self.body.n[i])
        q = q + n * np.where(near, np.clip(.002 - depth, 0, .006), 0)[:, None]
        q = q + n * (.009 * (1 - smooth(-.80, -.76, q[:, 1])))[:, None]
        _, i = cKDTree(self.p[:self.count]).query(q)
        return q, t, self.arm[i]


# --- Trousers ------------------------------------------------------------------------------------

def leg_reach(body, side, y):
    """Centre of a leg at a height, and how far its outline reaches in each column's direction."""
    t = body.sides[side]
    s = W.section(body.p, t, body.p[:, 1] - max(y, -.80))[:, [0, 2]] * [side, 1]
    q = W.hull(s)
    c = (q.min(0) + q.max(0)) / 2
    a = -np.pi * W.OUTER / W.COLS + 2 * np.pi * np.arange(W.COLS) / W.COLS
    ray = np.stack([np.cos(a), np.sin(a)], 1)
    w = np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0])
    o = np.argsort(w)
    r = np.linalg.norm(q - c, axis=1)[o]
    w = w[o]
    reach = np.interp((a + np.pi) % (2 * np.pi) - np.pi, np.r_[w[-1] - 2 * np.pi, w, w[0] + 2 * np.pi], np.r_[r[-1], r, r[0]])
    return c, ray, reach


def trousers(fig, hem, wide, ease, drop=.034, cuff=0., step=.0165):
    """`wide` maps heights to the least radius of a leg and `ease` to the room over the skin.
    `drop` is how far the crotch hangs, and `cuff` the height of a ribbed ankle."""
    body, O, C, I = fig.body, W.OUTER, W.COLS, W.INNER
    p, ids = [], {}

    def add(key, at):
        ids[key] = len(p)
        p.append(np.asarray(at, float))
    R = lambda y: np.interp(-y, *np.array(wide).T)
    E = lambda y: np.interp(-y, *np.array(ease).T)
    levels = np.linspace(W.WAIST + .008, W.JOIN, 10)
    for r, y in enumerate(levels):
        q = W.hull(W.section(body.p, body.t, body.p[:, 1] - y)[:, [0, 2]])
        front = np.argmin(np.where(q[:, 1] < q[:, 1].mean(), np.abs(q[:, 0]), 9))
        q = np.roll(q, -front, 0)[(np.arange(2 * O) * len(q)) // (2 * O)]
        q[[0, O], 0] = 0
        c = q.mean(0)
        d = (q - c) / np.linalg.norm(q - c, axis=1, keepdims=True)
        # The waistband sits snugly; the room starts below it.
        q = q + d * (.0045 + (E(y) - .0045) * min(max(r - 1, 0) / 5, 1))
        q[[0, O], 0] = 0
        for k in range(2 * O):
            add(('t', r, k), [q[k, 0], y, q[k, 1]])
    last = len(levels) - 1
    front, back = p[ids['t', last, 0]], p[ids['t', last, O]]
    for k in range(1, I):
        a = np.pi * k / I
        add(('g', k), (front + back) / 2 + (back - front) / 2 * -np.cos(a) + [0, -drop * np.sin(a) ** .7, 0])

    def top(side, c):
        if c <= O:
            return ('t', last, c if side > 0 else (2 * O - c) % (2 * O))
        return ('g', C - c)
    faces, start = [], W.LEG_TOP - max(drop - .034, 0)
    n_top = 5
    rows = np.linspace(start, hem, max(int(round((start - hem) / step)) + 1, 3))
    span = 2 * np.pi / C
    for side in (1, -1):
        rings = []
        for y in rows:
            c, ray, reach = leg_reach(body, side, y)
            r = np.maximum(reach + E(y), R(y))
            if cuff:
                r = r + (reach + .006 - r) * (1 - smooth(hem + cuff, hem + cuff + .035, y))
            c = c + [max(r[(np.abs(ray[:, 0] + 1)).argmin()] - c[0] + .006, 0) * .55, 0]
            q = c + ray * r[:, None]
            q[:, 0] = np.maximum(q[:, 0], .005)
            rings.append(np.c_[q[:, 0] * side, np.full(C, y), q[:, 1]])
        head = np.array([p[ids[top(side, c)]] for c in range(C)])
        rings = [head + (rings[0] - head) * k / n_top for k in range(1, n_top)] + rings
        for r, q in enumerate(rings):
            for c in range(C):
                add((side, r, c), q[c])

        def key(r, c):
            return top(side, c % C) if r < 0 else (side, r, c % C)
        for r in range(-1, len(rings) - 1):
            for c in range(C):
                q = [(key(r, c), c, r), (key(r, c + 1), c + 1, r), (key(r + 1, c + 1), c + 1, r + 1), (key(r + 1, c), c, r + 1)]
                faces.append((q if side < 0 else q[::-1], side))
    for r in range(last):
        for c in range(2 * O):
            d = (c + 1) % (2 * O)
            u, v = (c, c + 1) if c < O else (2 * O - c, 2 * O - c - 1)
            q = [(('t', r, c), u, r - last - 1), (('t', r, d), v, r - last - 1), (('t', r + 1, d), v, r - last), (('t', r + 1, c), u, r - last)]
            faces.append((q[::-1], 0 if c < O else 2))
    p = np.array(p)
    vert, u, tri, made = [], [], [], {}
    for q, part in faces:
        out = []
        for name, a, v in q:
            k = (name, part, a, v)
            if k not in made:
                made[k] = len(vert)
                vert.append(ids[name])
                u.append(a / C)
            out.append(made[k])
        if int(q[0][1] + q[0][2]) % 2:
            tri += [[out[0], out[1], out[2]], [out[0], out[2], out[3]]]
        else:
            tri += [[out[1], out[2], out[3]], [out[1], out[3], out[0]]]
    p, t = p[vert], np.array(tri)[:, ::-1]
    # Column share, height over the hem, distance from the waist.
    info = np.c_[u, p[:, 1] - hem, p[:, 1].max() - p[:, 1]]
    return p, t, info


# --- Tops ----------------------------------------------------------------------------------------

def along(q):
    """How far down the arm a point lies, from 0 at the shoulder to 1 at the wrist."""
    axis = WRIST - SHOULDER
    return ((np.abs(q[:, :1]) * [1, 0, 0] + q * [0, 1, 1]) - SHOULDER) @ axis / (axis @ axis)


def top(fig, hem, sleeve, room, arm_room, hang, neck, size=.0145, rib=0., arm_end=None):
    """Shell around the torso and arms. `room` is the space over the chest, `hang` how much of the
    chest's width is kept below it, `neck` the collar heights in front and behind, `sleeve` where
    the sleeves end along the arm, and `rib` the height of a gathered hem."""
    P, N, arm = fig.p[:fig.count], fig.n[:fig.count], fig.arm[:fig.count]
    b = fig.body
    lo, cell, grid, q, skin, limb = fig.shell()
    # Torso below the arms: outline of each level, which hangs from the widest level above it.
    levels, turns = np.linspace(hem - .04, .46, 64), np.linspace(-np.pi, np.pi, 145)
    axis, rays = np.array([0, .035]), np.stack([np.sin(turns), np.cos(turns)], 1)
    reach = []
    for h in levels:
        s = W.section(b.p, b.t, b.p[:, 1] - h)[:, [0, 2]] - axis
        s = s[np.abs(s[:, 0]) < np.interp(h, [.10, .20, .40], [.22, .160, .185])]
        reach.append(((s @ rays.T).max(0) / np.maximum(rays @ rays.T, 1e-6)).min(1))
    reach = np.array(reach) + room
    for k in range(len(levels) - 2, -1, -1):
        reach[k] = np.maximum(reach[k], reach[k + 1] * hang)
    if rib:
        k = (1 - smooth(hem + rib, hem + rib + .05, levels))[:, None]
        reach += (np.minimum(reach, reach + .012 - room) - reach) * k
    d = q[:, [0, 2]] - axis
    a = np.arctan2(d[:, 0], d[:, 1])
    r = RegularGridInterpolator((levels, turns), gaussian_filter(reach, (1, 1)))(np.c_[np.clip(q[:, 1], levels[0], levels[-1]), a])
    tube = np.linalg.norm(d, axis=1) - r
    k = smooth(.36, .45, q[:, 1])
    trunk = tube + (skin - room * .55 - tube) * k
    limb = skin + (limb - skin) * smooth(.22, .36, along(q))
    # Loose sleeves widen from the shoulder down, and gather again at a ribbed cuff.
    w = along(q)
    grow = arm_room * (.55 + .45 * smooth(.05, .45, w))
    if rib:
        grow += (.007 - grow) * smooth(sleeve - .13, sleeve - .04, w)
    limb = limb - grow
    # Below the armpit the sleeve and the body of the shirt keep apart.
    ys = np.linspace(hem - .05, .33, 40)
    gap = []
    for h in ys:
        m = np.abs(P[:, 1] - h) < .012
        x = np.abs(P[m, 0])
        inner = x[arm[m] > .9].min() if (arm[m] > .9).any() else .30
        outer = x[arm[m] < .1].max()
        gap.append((inner + outer) / 2 if inner < .30 else .30)
    mid = np.interp(q[:, 1], ys, gaussian_filter(np.array(gap), 2)) + .12 * smooth(.27, .33, q[:, 1])
    x = np.abs(q[:, 0])
    trunk = np.maximum(trunk, x - mid + .004)
    limb = np.maximum(limb, (np.interp(q[:, 1], ys, gaussian_filter(np.array(gap), 2)) + .004 - x) - .20 * smooth(.27, .33, q[:, 1]))
    limb = np.where(w > sleeve + .10, np.maximum(limb, .02), limb)
    h = np.maximum(.022 - np.abs(trunk - limb), 0) / .022
    field = np.minimum(trunk, limb) - h * h * .022 / 4 * smooth(.24, .32, q[:, 1])
    field = gaussian_filter(field.reshape(grid), .9)
    p, t, _, _ = marching_cubes(field, 0)
    p, t = p * cell + lo, t[:, ::-1].astype(int)
    p, t, _ = biggest(p, t)
    p, t = W.clip(p, t, hem - p[:, 1])
    _, i = cKDTree(P).query(p)
    p, t = W.clip(p, t, np.where((arm[i] > .5) & (np.abs(p[:, 0]) > .15), along(p) - sleeve, -1))
    collar = lambda q: np.interp(q[:, 2], [-.03, .11], neck) + 1.6 * np.maximum(np.abs(q[:, 0]) - .058, 0)
    p, t = W.clip(p, t, p[:, 1] - collar(p))
    p, t, _ = biggest(p, t)
    p, t = even(p, t, size)
    f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    if (f * (p[t].mean(1) - [0, .2, .04])).sum() < 0:
        t = t[:, ::-1]
    p, t, _ = biggest(p, t)
    # How much a vertex is sleeve, distance from the hem or cuff, distance from the collar.
    _, i = cKDTree(P).query(p)
    low = fig.arm[i] * (np.abs(p[:, 0]) > .15)
    length = np.linalg.norm(WRIST - SHOULDER)
    cuff = np.where(low > .3, (sleeve - along(p)) * length, 9)
    info = np.c_[low, np.minimum(np.maximum(p[:, 1] - hem, 0), np.maximum(cuff, 0)), np.maximum(collar(p) - p[:, 1], 0)]
    return p, t, info


def hood(fig, neck):
    """A hood lying on the back: a soft roll around the collar that is thickest behind."""
    n, m = 64, 14
    p = []
    P = fig.p[:fig.count]
    ring = P[np.abs(P[:, 1] - .585) < .012]
    ring = ring[np.abs(ring[:, 0]) < .075]
    cx, cz = 0, (ring[:, 2].min() + ring[:, 2].max()) / 2
    rx, rz = np.abs(ring[:, 0]).max() + .017, (ring[:, 2].max() - ring[:, 2].min()) / 2 + .017
    for i in range(n):
        a = 2 * np.pi * i / n
        k = (1 - np.cos(a)) / 2                      # 0 in front, 1 behind.
        out = np.array([np.sin(a), 0, -np.cos(a)])
        c = np.array([cx + rx * np.sin(a), neck[0] + .004 + (neck[1] - neck[0] + .004) * k ** .8, cz - rz * np.cos(a)])
        thick, long = .011 + .012 * k, .014 + .050 * k ** 2.2
        for j in range(m):
            b = 2 * np.pi * j / m
            # The section leans outwards and hangs down the back.
            u, v = np.cos(b) * long, np.sin(b) * thick
            lean = .35 + .75 * k
            along_, up = np.cos(lean), -np.sin(lean)
            q = c + out * (u + long * .55) * along_ + [0, (u + long * .55) * up, 0]
            q = q + (out * np.sin(lean) + [0, np.cos(lean), 0]) * v
            p.append(q)
    p = np.array(p)
    i, j = [x.ravel() for x in np.meshgrid(np.arange(n), np.arange(m), indexing='ij')]
    v = lambda a, b: (a % n) * m + b % m
    t = np.r_[np.c_[v(i, j), v(i + 1, j), v(i + 1, j + 1)], np.c_[v(i, j), v(i + 1, j + 1), v(i, j + 1)]]
    c = p.reshape(n, m, 3).mean(1).repeat(m, 0)
    if np.einsum('ij,ij->i', W.normals(p, t), p - c).mean() < 0:
        t = t[:, ::-1]
    # Marked by a negative first value: it stays where it is instead of being simulated.
    return p, t, np.c_[np.full(len(p), -1.), np.full(len(p), .2), np.full(len(p), .2)]


# --- Shoes ---------------------------------------------------------------------------------------

def shoes(fig, height, room=.007):
    """Pair of shoes up to `height`, and for each vertex its place along the foot, across, and up."""
    P, N = fig.p[:fig.count], fig.n[:fig.count]
    out = []
    for side in (1, -1):
        m = (P[:, 1] < height + .05) & (P[:, 0] * side > 0)
        foot = P[m]
        low = foot[foot[:, 1] < -.85]
        c = low[:, [0, 2]].mean(0)
        _, _, axes = np.linalg.svd(low[:, [0, 2]] - c, full_matrices=False)
        d = axes[0] * (1 if axes[0][1] < 0 else -1)          # Towards the toes.
        s = (low[:, [0, 2]] - c) @ d
        cell = .0045
        lo, hi = foot.min(0) - .03, foot.max(0) + .03
        lo[1] = FLOOR - SOLE - .012
        g = np.stack(np.meshgrid(*[np.arange(a, b, cell) for a, b in zip(lo, hi)], indexing='ij'), -1)
        q = g.reshape(-1, 3)
        dist, i = cKDTree(foot).query(q, 3, workers=-1)
        sd = np.einsum('ijk,ijk->ij', q[:, None] - foot[i], N[m][i]).mean(1)
        skin = np.where(np.abs(sd) < dist[:, 0], sd, np.sign(sd) * dist[:, 0]) - room
        # The toes share one rounded box.
        sock = W.ConvexHull(foot[foot[:, 1] < -.815])
        box = (q @ sock.equations[:, :3].T + sock.equations[:, 3]).max(1) - room * .6
        h = np.maximum(.02 - np.abs(skin - box), 0) / .02
        upper = np.minimum(skin, box) - h * h * .005
        flat = W.ConvexHull(low[:, [0, 2]])
        edge = (q[:, [0, 2]] @ flat.equations[:, :2].T + flat.equations[:, 2]).max(1) - room - .0045
        rise = .012 * smooth(.6, 1., ((q[:, [0, 2]] - c) @ d) / s.max())    # The toe curls up a little.
        sole = np.maximum(edge, np.maximum(FLOOR - SOLE + rise * .55 - q[:, 1], q[:, 1] - (FLOOR + .008 + rise)))
        upper = np.maximum(upper, FLOOR - q[:, 1])
        f = gaussian_filter(np.minimum(upper, sole).reshape(g.shape[:3]), .8)
        p, t, _, _ = marching_cubes(f, 0)
        p, t = p * cell + lo, t[:, ::-1].astype(int)
        p, t = W.clip(p, t, p[:, 1] - height)
        p, t, _ = biggest(p, t)
        p, t = even(p, t, .0078, 6)
        if np.einsum('ij,ij->i', W.normals(p, t), p - foot.mean(0)).mean() < 0:
            t = t[:, ::-1]
        r = p[:, [0, 2]] - c
        out.append((p, t, np.c_[(r @ d - s.min()) / (s.max() - s.min()), (r @ [-d[1], d[0]]) * side, p[:, 1] - FLOOR]))
    a, b = out
    return np.r_[a[0], b[0]], np.r_[a[1], b[1] + len(a[0])], np.r_[a[2], b[2]]


# --- Packing -------------------------------------------------------------------------------------

def join(a, b):
    return np.r_[a[0], b[0]], np.r_[a[1], b[1] + len(a[0])], np.r_[a[2], b[2]]


def cover(fig, name, p, info, slot):
    """Body vertices that a garment hides for good: under it, and well away from its openings."""
    hide = np.zeros(len(fig.p), bool)
    if name in ('tights', 'skirt', 'midi'):
        return fig.under & (fig.p[:, 1] < .2) & (fig.p[:, 1] > .06) if name != 'tights' else hide
    keep = info[:, 0] >= 0
    p, info = p[keep], info[keep]
    limb = info[:, 0] > .5 if slot == 'top' else np.zeros(len(p), bool)
    is_arm = fig.arm > .5
    body = fig.p[:, 1] < .62
    body[fig.count:] &= fig.under[fig.count:]
    for part in (False, True):
        m, b = limb == part, body & (is_arm == part)
        if not m.any():
            continue
        d, i = cKDTree(p[m]).query(fig.p[b])
        edge = info[m][i]
        # A shoe only opens at its top.
        inside = (p[:, 1].max() - fig.p[b, 1] if slot == 'shoes' else np.minimum(edge[:, 1], edge[:, 2] + (.03 if slot != 'top' else 0)))
        hide[np.where(b)[0][(d < .13) & (inside > (.012 if slot == 'shoes' else .022) + d * .8)]] = True
    # Underwear goes as a whole.
    if slot != 'shoes':
        hide |= fig.under & ((fig.p[:, 1] < .2) == (slot == 'bottom'))
    if slot == 'shoes':
        hide &= fig.p[:, 1] < p[:, 1].max()
    return hide


def swing_skirt(fig, length, flare, cols, rows):
    (p, t), uv = W.skirt(fig.body, length, flare, cols, rows)
    return p, t, np.c_[uv[:, 0] / cols, p[:, 1] - p[:, 1].min(), p[:, 1].max() - p[:, 1]]


def vest(fig):
    p, t = W.tank(fig.p[:fig.count], fig.skin, fig.body)
    return p, t, np.c_[np.zeros(len(p)), p[:, 1] - p[:, 1].min(), np.full(len(p), .2)]


def hose(fig):
    p, t, uv = W.tights(fig.body)
    return p, t, np.c_[uv, np.zeros(len(p))]


def under(fig, p, t, arm, slot, reach):
    """Body vertices that a garment hides: at most `reach` under it, and not near one of its edges."""
    edge = S.open_edge(len(p), t)
    trunk, sleeve = arm <= .5, arm > .5
    edge |= trunk & (p[:, 1] < p[trunk, 1].min() + .02)        # Folded hems have their edge inside.
    if sleeve.sum() > 20:
        along = np.abs(p[:, 0]) * .238 - p[:, 1] * .971
        edge |= sleeve & (along > along[sleeve].max() - .025)
    margin = cKDTree(p[edge]).query(p)[0]
    hide = np.zeros(len(fig.p), bool)
    body = fig.p[:, 1] < .62
    body[fig.count:] &= fig.under[fig.count:]
    for limb in (False, True):
        m, b = (arm > .5) == limb, body & ((fig.arm > .5) == limb)
        if m.sum() < 20 or slot != 'top' and limb:
            continue
        d, i = cKDTree(p[m]).query(fig.p[b])
        hide[np.where(b)[0][(d < (min(reach, .035) if limb else reach)) & (margin[m][i] > .024 + d * .5)]] = True
    if slot != 'shoes':
        hide |= fig.under & ((fig.p[:, 1] < .2) == (slot == 'bottom'))
    else:
        hide = (fig.p[:, 1] < p[:, 1].max() - .02) & (cKDTree(p).query(fig.p)[0] < .06)
    return hide


def styles(fig):
    man = fig.sex == 'm'
    hem = FLOOR - SOLE
    yield 'cargo', 'bottom', 'twill', trousers(fig, hem - .030, [(-.1, .0), (.10, .098), (.45, .108), (.93, .112)], [(-.1, .008), (.03, .020), (.12, .026), (.9, .03)], .062)
    yield 'joggers', 'bottom', 'fleece', trousers(fig, FLOOR + .032, [(-.1, .0), (.10, .086), (.5, .088), (.72, .080), (.93, .060)], [(-.1, .007), (.03, .014), (.12, .018), (.9, .02)], .050, cuff=.045)
    yield 'shorts', 'bottom', 'twill', trousers(fig, -.455, [(-.1, .0), (.10, .098), (.5, .116)], [(-.1, .007), (.03, .015), (.12, .020), (.9, .03)], .050)
    yield 'skirt', 'bottom', 'cotton', swing_skirt(fig, .375, .052, 84, 25)
    yield 'midi', 'bottom', 'cotton', swing_skirt(fig, .66, .115, 90, 38)
    neck = (.525, .585) if not man else (.528, .592)
    yield 'hoodie', 'top', 'fleece', join(top(fig, -.075, 1.03, .024, .023, .98, neck, rib=.045), hood(fig, neck))
    yield 'tank', 'top', 'cotton', vest(fig)
    yield 'tights', 'legs', 'cotton', hose(fig)
    yield 'sneakers', 'shoes', 'cotton', shoes(fig, -.815)
    yield 'boots', 'shoes', 'cotton', shoes(fig, -.725, .009)


def pack(sex):
    fig = Figure(sex)
    head, blob = {'sole': SOLE, 'count': fig.count, 'garments': []}, bytearray()

    def put(a, kind):
        while len(blob) % 4:
            blob.append(0)
        at = len(blob)
        blob.extend(np.ascontiguousarray(a, kind).tobytes())
        return [at, int(np.size(a))]
    q, t, arm = fig.proxy()
    head['skin'] = {'verts': put(np.c_[q, arm], '<f4'), 'tris': put(t, '<u4')}
    head['arms'] = put(np.round(fig.arm[:fig.count] * 255), 'u1')
    hidden = np.zeros(len(fig.p), int)

    def add(name, slot, fabric, p, t, info, hide, **more):
        assert np.isfinite(p).all() and np.isfinite(info).all() and t.max() < len(p) < 65536
        e = W.edges(t)
        length = np.linalg.norm(p[e[:, 0]] - p[e[:, 1]], axis=1)
        d, i = fig.body.tree.query(p)
        depth = np.einsum('ij,ij->i', p - fig.body.p[i], fig.body.n[i])
        bit = len(head['garments'])
        hidden[hide] |= 1 << bit
        print(f'{sex} {name:10} {len(p):5} points, edges {length.min()*1e3:4.1f}..{length.max()*1e3:4.1f} mm, closest {depth.min()*1e3:5.1f} mm, hides {hide.sum()}', flush=True)
        head['garments'].append({'name': name, 'slot': slot, 'fabric': FABRICS[fabric], 'bit': bit, 'hem': float(p[:, 1].min()), 'verts': put(np.c_[p, info], '<f4'), 'drape': put(p, '<f4'), 'tris': put(t, '<u2'), **more})
    for name, slot, fabric, (p, t, info) in styles(fig):
        add(name, slot, fabric, p, t, info, under(fig, p, t, np.zeros(len(p)), slot, .03) if name == 'tank' else cover(fig, name, p, info, slot))
    # What was downloaded: texture corners, and what is held or how far it follows the arm.
    skin = slice(0, fig.count)
    src = S.Source(sex, fig.p[skin], fig.n[skin])
    limb = cKDTree(fig.p[skin])
    for name, (slot, fabric, _, tex, moving) in S.CLOTHES.items():
        p, t, tu, uv = S.garment(src, name, SOLE, FLOOR)
        d, i = limb.query(p, 8)
        arm = (fig.arm[skin][i] / (d + 1e-3)).sum(1) / (1 / (d + 1e-3)).sum(1) * (slot == 'top')
        if moving:
            neck = p[S.open_edge(len(p), t) & (p[:, 1] > .48)] if slot == 'top' else p
            held = cKDTree(neck).query(p)[0] < .014 if slot == 'top' else p[:, 1] > np.percentile(p[:, 1], 99) - .022
            extra = held.astype(float)
        else:
            extra = arm
        hide = under(fig, p, t, arm, slot, .12 if slot == 'bottom' else .09)
        q, t, info = S.unwrapped(p, t, tu, uv, extra)
        add(name, slot, fabric, q, t, info, hide, tex=tex, moving=moving)
    for name in S.HAIR:
        p, t, tu, uv, swing = S.head_of_hair(src, name)
        q, t, info = S.unwrapped(p, t, tu, uv, swing)
        add(name, 'hair', 'cotton', q, t, info, np.zeros(len(fig.p), bool), tex='hair_' + name, moving=False)
    head['hidden'] = put(hidden, '<u4')
    text = json.dumps(head, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    (W.WEB / f'clothes_{sex}.bin').write_bytes(np.array([len(text)], '<u4').tobytes() + text + bytes(blob))


if __name__ == '__main__':
    if sys.argv[1:] == ['textures']:
        (W.WEB / 'tex').mkdir(exist_ok=True)
        S.textures(W.WEB / 'tex')
    else:
        for sex in sys.argv[1:] or ('f', 'm'):
            pack(sex)
