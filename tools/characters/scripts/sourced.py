"""Fits downloaded clothes, shoes, and hair to the characters.

The models are MakeHuman's, released under CC0 1.0 (see ../CLOTHES.md), as packed in the npm package
ara3d-data 1.4.0. This module reads them, poses them like our figures, and moves them so that they
sit on our skin as they sat on theirs. styles.py calls it, and packs the result.

    npm pack ara3d-data@1.4.0 && tar xf ara3d-data-1.4.0.tgz
    ARA3D_DATA=$PWD/package/assets python3 tools/characters/scripts/styles.py
"""
import gzip
import json
import os
import struct
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

DATA = Path(os.environ.get('ARA3D_DATA', 'package/assets'))
TYPES = {'Uint32Array': '<u4', 'Float32Array': '<f4', 'Uint8Array': 'u1', 'Uint16Array': '<u2', 'Int16Array': '<i2', 'Int32Array': '<i4', 'Int8Array': 'i1'}
# Where our figures have the joints of theirs, right side, in metres. The arms hang lower.
JOINTS = {
    'upperarm01': (.150, .480, .072), 'lowerarm01': (.207, .280, .075), 'wrist': (.279, .030, .012), 'hand': (.292, -.090, -.012),
    'upperleg02': (.100, .040, .048), 'lowerleg01': (.142, -.400, .036), 'foot': (.195, -.800, .036),
}


def pack(name):
    b = gzip.decompress((DATA / name).read_bytes())
    assert b[:4] == b'MHP1'
    k = struct.unpack('<I', b[4:8])[0]
    head = json.loads(b[8:8 + k])
    return head['meta'], {a['name']: np.frombuffer(b, TYPES[a['type']], a['length'], 8 + k + a['offset']) for a in head['arrays']}


def triangles(a):
    s = a.get('faceSizes', np.full(len(a['faceVerts']) // 4, 4))
    at = np.arange(len(s)) * 4 if len(a['faceVerts']) == 4 * len(s) else np.r_[0, np.cumsum(s)[:-1]]
    q = at[s == 4]
    t = np.r_[np.c_[at, at + 1, at + 2], np.c_[q, q + 2, q + 3]]
    return a['faceVerts'][t].astype(int), a['faceUVs'][t].astype(int)


def morph(name):
    meta, a = pack(f'web/targets/{name}.pack')
    at, n, unit = list(meta['targets'].values())[0]
    i = np.cumsum(a['idx'].astype(int))[at:at + n]
    axis = [np.cumsum((a[c + 'lo'].astype(int) | a[c + 'hi'].astype(int) << 8).astype('u2').astype('i2').astype(int))[at:at + n] * unit for c in 'xyz']
    return i, np.stack(axis, 1)


def smooth(lo, hi, x):
    s = np.clip((x - lo) / (hi - lo), 0, 1)
    return s * s * (3 - 2 * s)


def turn(a, b):
    """Smallest rotation that takes direction a to direction b."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, c = np.cross(a, b), a @ b
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


class Source:
    """Their body, posed like ours. `skin` is ours: points and normals without hair or underwear."""

    def __init__(self, sex, points, normals):
        self.sex = sex
        meta, a = pack('base.pack')
        p = a['positions'].reshape(-1, 3).astype(float).copy()
        i, d = morph(f'macrodetails_caucasian-{dict(f="female", m="male")[sex]}-young')
        p[i] += d
        self.base = p
        bones = [b['name'] for b in meta['bones']]
        n = len(p)
        count = np.diff(a['wOff'].astype(int))
        self.weights = np.zeros((n, len(bones)))
        self.weights[np.repeat(np.arange(n), count), a['wBone'].astype(int)] = a['wVal']
        self.weights /= np.maximum(self.weights.sum(1, keepdims=True), 1e-9)
        self.joint = {k: p[v].mean(0) for k, v in meta['joints'].items()}
        self.plan(meta['bones'], points)
        self.ours, self.ours_n = points, normals
        t, _ = triangles(a)
        keep = (t < 13380).all(1)                  # What follows are helpers for clothes.
        self.tris = t[keep]
        q = self.pose(p, self.weights)
        used = np.unique(self.tris)
        self.theirs, self.theirs_n = q[used], normals_of(q, self.tris)[used]
        self.tree, self.our_tree = cKDTree(self.theirs), cKDTree(points)

    def plan(self, bones, points):
        """One affine map per bone. The trunk maps landmark to landmark, and each limb bone is turned onto ours."""
        flip = np.array([-1., 1., -1.])            # They face the other way.
        J = {k: v * flip * .1 for k, v in self.joint.items()}
        base = self.base[:13380] * flip * .1
        crown = base[:, 1].max()
        # Heights: crotch, shoulders, chin side of the neck, crown.
        a = np.array([J['upperleg02.R____head'][1], J['upperarm01.R____head'][1], J['neck03____head'][1], crown])
        b = np.array([JOINTS['upperleg02'][1], JOINTS['upperarm01'][1], .610, points[:, 1].max()])
        middle_a = (J['neck01____head'][2] + J['upperleg02.R____head'][2]) / 2
        maps = {}

        def trunk(p, w=1.):
            y = np.interp(p[:, 1], a, b)
            y = np.where(p[:, 1] < a[0], b[0] + p[:, 1] - a[0], np.where(p[:, 1] > a[-1], b[-1] + p[:, 1] - a[-1], y))
            return np.c_[p[:, 0] * .95, y, (p[:, 2] - middle_a) * .97 + .062]
        for side, sign in (('R', 1), ('L', -1)):
            S = np.array([sign, 1, 1])
            for chain in ((('upperarm01', 'upperarm02'), 'upperarm01', 'lowerarm01'), (('lowerarm01', 'lowerarm02'), 'lowerarm01', 'wrist'), (('wrist',), 'wrist', 'hand'), (('upperleg01', 'upperleg02'), 'upperleg02', 'lowerleg01'), (('lowerleg01', 'lowerleg02'), 'lowerleg01', 'foot')):
                names, j0, j1 = chain
                h = J[f'{j0}.{side}____head']
                e = J[f'{j1}.{side}____head'] if j1 != 'hand' else J[f'finger3-1.{side}____head'] * 2 - h
                h2, e2 = np.array(JOINTS[j0]) * S, np.array(JOINTS[j1]) * S
                R = turn(e - h, e2 - h2)
                d = (e - h) / np.linalg.norm(e - h)
                k = np.linalg.norm(e2 - h2) / np.linalg.norm(e - h)
                M = R @ (np.eye(3) * (.95 if 'leg' in j0 else .97) + np.outer(d, d) * (k - (.95 if 'leg' in j0 else .97)))
                for nm in names:
                    maps[f'{nm}.{side}'] = M, h2 - M @ h
            f2 = np.array(JOINTS['foot']) * S
            f = J[f'foot.{side}____head']
            maps[f'foot.{side}'] = np.eye(3), f2 - f
        limb, order, named = np.zeros(len(bones), int), [None], [('', 0)]
        parent = {b['name']: b['parent'] for b in bones}
        for i, bone in enumerate(bones):
            q = bone['name']
            while q and q not in maps:
                q = parent[q]
            if q:
                order.append(maps[q])
                named.append((q, i))
                limb[i] = len(order) - 1
        self.limb, self.maps, self.trunk_map, self.flip, self.named = limb, order, trunk, flip, named

    def pose(self, p, w):
        p = p * self.flip * .1
        out = self.trunk_map(p) * w[:, self.limb == 0].sum(1)[:, None]
        for i, m in enumerate(self.maps[1:], 1):
            s = w[:, self.limb == i].sum(1)
            if s.any():
                out += (p @ m[0].T + m[1]) * s[:, None]
        return out

    def model(self, name):
        """Points as they sit on their posed body, triangles, and texture corners."""
        meta, a = pack(f'proxies/{name}.pack')
        r, w, o = a['refs'].reshape(-1, 3).astype(int), a['weights'].reshape(-1, 3), a['offsets'].reshape(-1, 3)
        p = self.base
        s = [abs(p[e[0]][k] - p[e[1]][k]) / e[2] if e else 1. for k, e in enumerate(meta.get('scale') or [None] * 3)]
        at = (p[r] * w[..., None]).sum(1) + o * s
        ww = np.clip((self.weights[r] * w[..., None]).sum(1), 0, None)
        arms = [i for i, (n, _) in enumerate(self.named) if n.startswith(('upperarm', 'lowerarm', 'wrist'))]
        self.sleeve = (ww[:, np.isin(self.limb, arms)].sum(1) / ww.sum(1))
        t, tu = triangles(a)
        return self.pose(at, ww / ww.sum(1, keepdims=True)), t, tu, a['uvs'].reshape(-1, 2).astype(float)

    def seat(self, p, t, least=.004, rounds=30, reach=.03, soft=6):
        """Moves cloth from their skin onto ours: as far out as it was, and at least `least`."""
        A = around(len(p), t)
        d0, i0 = self.tree.query(p)
        was = np.einsum('ij,ij->i', p - self.theirs[i0], self.theirs_n[i0])
        want = np.maximum(was, least)
        q = p.copy()
        for k in range(rounds):
            d, i = self.our_tree.query(q, 6)
            sd = np.einsum('ijk,ijk->ij', q[:, None] - self.ours[i], self.ours_n[i]).mean(1)
            sd = np.where(np.abs(sd) < d[:, 0], sd, np.sign(sd) * d[:, 0])
            n = self.ours_n[i].mean(1)
            n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
            hug = 1 - smooth(reach * .4, reach, was)
            gap = np.where(want > sd, want - sd, (want - sd) * hug)
            move = n * np.clip(gap, -.03, .06)[:, None]
            last = k >= rounds - 6
            for _ in range(1 if last else soft):
                move = move * .3 + (A @ move) * .7
            q += move * (.9 if last else .6)
        return q


def around(n, t):
    """Averages over neighbours."""
    e = np.r_[t[:, :2], t[:, 1:], t[:, [2, 0]]]
    m = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    m.data[:] = 1
    s = np.asarray(m.sum(1)).ravel()
    m = m.multiply(1 / np.maximum(s, 1)[:, None]).tocsr()
    return m


def normals_of(p, t):
    f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    n = np.stack([np.bincount(t.ravel(), np.repeat(f[:, k], 3), len(p)) for k in range(3)], 1)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


def parts(n, t):
    """Which connected piece every vertex belongs to."""
    return connected_components(coo_matrix((np.ones(3 * len(t)), (t.ravel(), np.roll(t, 1, 1).ravel())), shape=(n, n)), False)[1]


# --- Garments ------------------------------------------------------------------------------------

def finer(p, t, tu, uv, most):
    """Splits edges longer than `most`, keeping texture corners. The new points round the shape a little."""
    for _ in range(4):
        e = np.sort(np.stack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]], 1).reshape(-1, 2), 1)
        key, inv, count = np.unique(e, axis=0, return_inverse=True, return_counts=True)
        inv = inv.reshape(-1, 3)
        length = np.linalg.norm(p[key[:, 0]] - p[key[:, 1]], axis=1)
        cut = length > most
        if not cut.any():
            break
        new = np.full(len(key), -1)
        new[cut] = len(p) + np.arange(cut.sum())
        n = normals_of(p, t)
        a, b = key[cut].T
        mid = (p[a] + p[b]) / 2
        # Midpoint of the curve that the normals describe, half way there.
        d = p[b] - p[a]
        bulge = (np.einsum('ij,ij->i', n[a], d)[:, None] * n[a] - np.einsum('ij,ij->i', n[b], d)[:, None] * n[b]) / 8
        flat = np.einsum('ij,ij->i', n[a], n[b]) > .5
        mid += bulge * (flat & (count[cut] == 2))[:, None] * -.8
        side = np.sort(np.stack([tu, np.roll(tu, -1, 1)], 2).reshape(-1, 2), 1)
        want = new[inv].ravel() >= 0
        corner, at = np.unique(side[want], axis=0, return_inverse=True)
        mu = np.full(3 * len(t), -1)
        mu[want] = len(uv) + at.ravel()
        mu = mu.reshape(-1, 3)
        uv = np.r_[uv, uv[corner].mean(1)]
        p = np.r_[p, mid]
        T, U = [], []
        for (x, y, z), (ux, uy, uz), (i, j, k), (ui, uj, uk) in zip(t, tu, new[inv], mu):
            V, C = {'x': x, 'y': y, 'z': z, 'i': i, 'j': j, 'k': k}, {'x': ux, 'y': uy, 'z': uz, 'i': ui, 'j': uj, 'k': uk}
            how = {(0, 0, 0): 'xyz', (1, 1, 1): 'xik iyj kjz ijk', (1, 0, 0): 'xiz iyz', (0, 1, 0): 'xyj xjz', (0, 0, 1): 'xyk kyz',
                   (1, 1, 0): 'iyj xij xjz', (0, 1, 1): 'jzk yjk xyk', (1, 0, 1): 'xik iyk kyz'}[(int(i >= 0), int(j >= 0), int(k >= 0))]
            for f in how.split():
                T.append([V[c] for c in f])
                U.append([C[c] for c in f])
        t, tu = np.array(T), np.array(U)
    return p, t, tu, uv


def pick(p, t, tu, keep):
    """Only the marked triangles."""
    t, tu = t[keep], tu[keep]
    used, inv = np.unique(t, return_inverse=True)
    return used, inv.reshape(-1, 3), tu


def unwrapped(p, t, tu, uv, extra):
    """One vertex per point and texture corner. The simulation welds them again by position."""
    pair, inv = np.unique(np.c_[t.ravel(), tu.ravel()], axis=0, return_inverse=True)
    return p[pair[:, 0]], inv.reshape(-1, 3), np.c_[uv[pair[:, 1]], extra[pair[:, 0]]]


def legs_wider(p, extra, drop, floor):
    """Turns straight trousers into baggy ones: `extra` lists how much wider they are at each height."""
    out = p.copy()
    ys, ws = zip(*sorted(extra))
    hip, knee, foot = (np.array(JOINTS[k]) for k in ('upperleg02', 'lowerleg01', 'foot'))
    w = np.interp(p[:, 1], ys, ws)
    for side in (1, -1):
        m = p[:, 0] * side >= 0
        q = p[m] * [side, 1, 1]
        s = (hip[1] - q[:, 1]) / (hip[1] - foot[1])
        axis = hip + np.clip(s, -.2, 1.1)[:, None] * (foot - hip)
        d = q - axis
        d[:, 1] = 0
        r = np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        q = q + d / r * w[m][:, None]
        leg = 1 - smooth(-.12, .0, q[:, 1])
        q[:, 0] = np.where(leg > 0, np.maximum(q[:, 0], .008 * leg), q[:, 0])
        out[m] = q * [side, 1, 1]
    low = p[:, 1].min()
    s = np.clip((-.10 - p[:, 1]) / (-.10 - low), 0, 1)
    out[:, 1] = p[:, 1] - s * (low - floor) - drop * (1 - smooth(-.02, .12, p[:, 1])) * (1 - s)
    return out


def taut(src, p, t, times, least):
    """Smooths cloth over the body as if it had some tension."""
    A = around(len(p), t)
    edge = open_edge(len(p), t)
    for _ in range(times):
        q = p * .5 + (A @ p) * .5
        q[edge] = p[edge]
        d, i = src.our_tree.query(q, 4)
        n = src.ours_n[i].mean(1)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        sd = np.einsum('ijk,ijk->ij', q[:, None] - src.ours[i], src.ours_n[i]).mean(1)
        p = q + n * np.clip(least - sd, 0, .03)[:, None] * (d[:, 0] < .05)[:, None]
    return p


def recut(src, p, t, sleeve, room, hem):
    """The same tee with more room and another length. The collar stays."""
    A, n = around(len(p), t), normals_of(p, t)
    for _ in range(12):
        n = A @ n
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    # Folded hems turn inwards, so what counts is the way out from the body.
    d, i = src.our_tree.query(p, 24)
    out = src.ours_n[i].mean(1)
    out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-9
    n = np.where((np.einsum('ij,ij->i', n, out) > .3)[:, None], n, out)
    collar = p[open_edge(len(p), t) & (p[:, 1] > .48)]
    free = smooth(.02, .16, cKDTree(collar).query(p)[0])
    q = p + n * (room * free)[:, None]
    low = p[sleeve < .5, 1].min()
    s = np.clip((.34 - p[:, 1]) / (.34 - low), 0, 1) * (1 - sleeve)
    q[:, 1] += s * (hem - low)
    if room > .02:                                 # Dropped shoulders make longer sleeves.
        q += sleeve[:, None] * np.clip((.46 - p[:, 1]) / .12, 0, 1)[:, None] * np.c_[np.sign(p[:, 0]) * .016, np.full(len(p), -.055), np.zeros(len(p))]
    edge = open_edge(len(p), t)
    for _ in range(8):                             # Evens out the armpits.
        q = np.where(edge[:, None], q, q * .4 + (A @ q) * .6)
    return q


def open_edge(n, t):
    e = np.sort(np.r_[t[:, :2], t[:, 1:], t[:, [2, 0]]], 1)
    key, count = np.unique(e, axis=0, return_counts=True)
    out = np.zeros(n, bool)
    out[key[count == 1].ravel()] = True
    return out


# name: slot, fabric, model, texture, whether it is simulated
CLOTHES = {
    'baggy': ('bottom', 'denim', 'outfit_male_casualsuit02', 'jeans', True),
    'jeans': ('bottom', 'denim', 'outfit_male_casualsuit01', 'shirt', True),
    'slim': ('bottom', 'denim', 'outfit_female_casualsuit01', 'slim', True),
    'wide': ('bottom', 'twill', 'outfit_male_elegantsuit01', 'suit', True),
    'trousers': ('bottom', 'twill', 'outfit_male_elegantsuit01', 'suit', True),
    'track': ('bottom', 'cotton', 'outfit_female_sportsuit01', 'track', True),
    'tee': ('top', 'cotton', 'outfit_male_casualsuit06', 'tee', True),
    'oversized': ('top', 'cotton', 'outfit_male_casualsuit06', 'tee', True),
    'crop': ('top', 'cotton', 'outfit_male_casualsuit06', 'tee', True),
    'longsleeve': ('top', 'cotton', 'outfit_male_casualsuit02', 'long', True),
    'shirt': ('top', 'cotton', 'outfit_male_casualsuit01', 'shirt', False),
    'striped': ('top', 'cotton', 'outfit_male_casualsuit03', 'striped', False),
    'jacket': ('top', 'twill', 'outfit_male_casualsuit05', 'jacket', False),
    'suit': ('top', 'twill', 'outfit_male_elegantsuit01', 'suit', False),
    'leather': ('shoes', 'cotton', 'shoes_shoes01', 'leather', False),
}
HAIR = {'long': 'hair_long01', 'ponytail': 'hair_ponytail01', 'bun': 'hair_rehmanpolanski_hair_bun_brown'}


def faces(name, model, p, t, tu, uv):
    """Which triangles of an outfit make up one garment."""
    c = uv[tu].mean(1)
    if model == 'outfit_male_casualsuit01':        # The shirt is sewn to the jeans; the pattern pieces are apart.
        jeans = (c[:, 0] > .35) & (c[:, 0] < .72) | (c[:, 0] < .31) & (c[:, 1] > .70) | (c[:, 0] > .71) & (c[:, 1] > .80)
        y = p[t].mean(1)[:, 1]
        return jeans & (y < .20) if name == 'jeans' else ~jeans
    l = parts(len(p), t)
    size = np.bincount(l)
    if model.startswith('shoes'):                  # Without the socks.
        return size[l[t[:, 0]]] > 400
    top = np.array([p[l == i, 1].max() for i in range(len(size))]) > .35
    return top[l[t[:, 0]]] == (CLOTHES[name][0] == 'top')


def shod(src, p):
    """Shoes grow to the length of our feet, and their soles touch the ground at the usual height."""
    out = p.copy()
    for side in (1, -1):
        m = p[:, 0] * side > 0
        a, b = (q[(q[:, 1] < -.86) & (q[:, 0] * side > 0)] for q in (src.theirs - [0, src.theirs[:, 1].min() + .898, 0], src.ours))
        for k, room in ((0, .004), (2, .004)):
            lo, hi, lo2, hi2 = a[:, k].min(), a[:, k].max(), b[:, k].min() - room, b[:, k].max() + room
            s = (hi2 - lo2) / (hi - lo)
            high = smooth(-.80, -.70, p[m, 1])         # The ankle keeps its size.
            out[m, k] = p[m, k] + (lo2 + (p[m, k] - lo) * s - p[m, k]) * (1 - high * .6)
    return out


def garment(src, name, sole, floor):
    slot, _, model, _, moving = CLOTHES[name]
    p, t, tu, uv = src.model(model)
    keep = faces(name, model, p, t, tu, uv)
    used, t, tu = pick(p, t, tu, keep)
    p = p[used]
    was, sleeve = cKDTree(p), src.sleeve[used]
    if slot == 'shoes':
        p = shod(src, p)
        low = p[:, 1].min()
        p[:, 1] = np.where(p[:, 1] < -.80, np.interp(p[:, 1], [low, -.80], [floor - sole, -.80]), p[:, 1])
        p, t, tu, uv = finer(p, t, tu, uv, .03)
        return p, t, tu, uv
    p, t, tu, uv = finer(p, t, tu, uv, .030 if moving else .034)
    d, i = was.query(p, 3)
    sleeve = (sleeve[i] / (d + 1e-4)).sum(1) / (1 / (d + 1e-4)).sum(1)
    q = src.seat(p, t, least=.0045 if slot == 'bottom' else .006)
    q = taut(src, q, t, 3 if slot == 'bottom' or not moving else 6, .0045 if slot == 'bottom' else .006)
    if name in ('oversized', 'crop'):
        q = recut(src, q, t, smooth(.25, .75, sleeve), *((.027, -.115) if name == 'oversized' else (.006, .150)))
    if name == 'baggy':
        q = legs_wider(q, [(.12, 0), (.03, .012), (-.12, .030), (-.45, .042), (-.85, .046)], .030, floor - sole - .012)
    if name == 'wide':
        q = legs_wider(q, [(.12, 0), (.03, .004), (-.12, .018), (-.45, .038), (-.85, .062)], 0., floor - sole + .012)
    return q, t, tu, uv


def head_of_hair(src, name):
    p, t, tu, uv = src.model(HAIR[name])
    q = src.seat(p, t, least=.003, rounds=16, reach=.05)
    # Long strands swing: how much, by how far they hang below the ears.
    return q, t, tu, uv, 1 - smooth(.52, .74, q[:, 1])


# --- Textures ------------------------------------------------------------------------------------

def textures(out):
    """Writes <name>.webp, the shade to multiply by the chosen colour, and <name>_n.webp: normal in red and
    green, and in blue how much of the chosen colour to take."""
    from PIL import Image, ImageFilter
    src = DATA / 'textures'
    size = (1024, 1024)

    def load(n, mode='RGB'):
        return np.asarray(Image.open(src / n).convert(mode).resize(size, Image.LANCZOS), float) / 255

    def save(name, rgb, normal, mask, quality=82):
        Image.fromarray((np.clip(rgb, 0, 1) * 255).astype('u1')).save(out / f'{name}.webp', quality=quality, method=6)
        n = np.dstack([normal[..., :2], mask])
        Image.fromarray((np.clip(n, 0, 1) * 255).astype('u1')).save(out / f'{name}_n.webp', quality=88, method=6)

    def soft(mask, r):
        return np.asarray(Image.fromarray((mask * 255).astype('u1')).filter(ImageFilter.MaxFilter(2 * r + 1)).filter(ImageFilter.GaussianBlur(1)), float) / 255
    ones, up = np.ones(size), np.dstack([np.full(size, .5)] * 2)
    grey = lambda n: np.repeat(load(n + '_dye.jpg', 'L')[..., None], 3, 2)
    o = 'outfit_'
    normal = lambda n: load(f'{o}{n}_normal.jpg')
    save('jeans', grey(o + 'male_casualsuit02'), normal('male_casualsuit02'), ones)
    save('slim', grey(o + 'female_casualsuit01'), normal('female_casualsuit01'), ones)
    save('shirt', grey(o + 'male_casualsuit01'), normal('male_casualsuit01'), ones)
    save('striped', grey(o + 'male_casualsuit03'), normal('male_casualsuit03'), ones)
    save('track', grey(o + 'female_sportsuit01'), normal('female_sportsuit01'), ones)
    # The shirts have a logo, so they are plain, and the simulation makes their creases.
    save('tee', np.full(size + (3,), .94), up, ones)
    save('long', np.full(size + (3,), .94), up, ones)
    # The shirt under the jacket keeps its own colours, and so do the shirt and tie under the suit.
    full, dye = load(o + 'male_casualsuit05.jpg'), grey(o + 'male_casualsuit05')
    red = soft(((full[..., 0] > full[..., 1] + .10) | (full.min(2) > .62)) & (np.indices(size)[0] < 640), 14) > .5
    y, x = np.indices(size)
    red &= ~((y > 560) & (x < 600))
    save('jacket', np.where(red[..., None], full, dye), normal('male_casualsuit05'), 1. - red)
    full, dye = load(o + 'male_elegantsuit01.jpg'), grey(o + 'male_elegantsuit01')
    white = (soft(full.max(2) > .42, 3) > .4) & (y < 480) | (x > 350) & (y < 185) & (x < 500 - np.maximum(y - 80, 0) * .9)
    save('suit', np.where(white[..., None], full, dye), up, 1. - white)
    full = load(o + 'shoes01.jpg')
    lum = full @ [.35, .5, .15]
    sock = (x > 850) & (y < 270)
    save('leather', np.where(sock[..., None], full, np.repeat(np.clip(lum / .42, 0, 1)[..., None], 3, 2)), load(o + 'shoes01_normal.jpg'), 1. - sock)
    for name, model in HAIR.items():
        im = Image.open(src / f'{model}_dye.png').convert('RGBA').resize(size, Image.LANCZOS)
        im.save(out / f'hair_{name}.webp', quality=80, alpha_quality=90, method=6)
