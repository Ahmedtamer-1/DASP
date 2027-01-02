#!/usr/bin/env python3
"""Cuts the underwear out of the packed bodies as garments of their own, with a thickness and rolled hems.

Usage: bake_underwear.py PACK_DIR [OUT_DIR]

Writes NAME_SEX.bin.gz for each piece and marks, in the body packs, the skin each one covers. The points and
triangles of the bodies stay as they are, and running it again changes nothing. Only how much arms and legs pull at the trunk is
corrected, see `calm`. All measures are metres on the resting body.
"""
import gzip, json, os, struct, sys
import numpy as np

SRC = sys.argv[1]; OUT = sys.argv[2] if len(sys.argv) > 2 else SRC
BITS = {'tube': 28, 'band': 29, 'brief': 30, 'trunks': 31}
MADE = {'f': ['tube', 'band', 'brief', 'trunks'], 'm': ['trunks']}
CLOTH = .0022   # How far the outside of the cloth is from the skin.
ROLL = .0012    # How far a hem reaches past its edge.
COVER = .009    # Skin this far inside an edge is left out.

def read(name):
    r = gzip.open(f'{SRC}/{name}.bin.gz').read(); k = struct.unpack('<I', r[:4])[0]
    return json.loads(r[4:4 + k]), bytearray(r[4 + k:])
def write(name, head, blob):
    h = json.dumps(head, separators=(',', ':')).encode(); h += b' ' * (-len(h) % 4)
    with open(f'{OUT}/{name}.bin.gz', 'wb') as f: f.write(gzip.compress(struct.pack('<I', len(h)) + h + bytes(blob), 6, mtime=0))
def ints(b, v):
    at, n, k, c = v; s = int(k[1]); a = np.frombuffer(bytes(b[at:at + n * c * s]), 'u1').reshape(s, c, n).astype(np.int64)
    z = sum(a[i] << (8 * i) for i in range(s)); d = (z >> 1) ^ -(z & 1); o = np.cumsum(d, 1) & ((1 << 8 * s) - 1)
    return (np.where(o >= 1 << (8 * s - 1), o - (1 << 8 * s), o) if k[0] == 'i' else o).T
def floats(b, v): return ints(b, v['q']) / 65535 * np.array(v['span']) + np.array(v['lo'])
def coded(a):
    """Differences down each column, zigzagged, and split into planes of bytes."""
    a = np.asarray(a); s = a.dtype.itemsize; top = 1 << (8 * s - 1)
    d = np.diff(a.astype(np.int64), axis=0, prepend=0) & (2 * top - 1); d = np.where(d >= top, d - 2 * top, d)
    z = ((d << 1) ^ (d >> 63)).astype(f'<u{s}'); return z.T.copy().view('u1').reshape(-1, s).T.tobytes()

def ramp(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, t): return a + (b - a) * t
def leg_line(x, rear):
    """How high the leg opening of the brief is. In front it is cut high and bows inwards, behind it follows the seat."""
    t = np.clip((x - .013) / .175, 0, 1); return -.041 + .155 * mix(t ** .66, t ** 1.12, rear)
def edge(name, sex, p, arm):
    """Roughly how far a point is from the edge of a piece, and negative inside."""
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]; rear = ramp(0, .085, z); sleeve = (arm - .25) * .06 - .1 * ramp(.06, 0, arm)
    if name == 'brief':
        slope = (leg_line(x + .002, rear) - leg_line(x - .002, rear)) / .004
        leg = (leg_line(x, rear) - y) / np.sqrt(1 + slope * slope)
        waist = y - mix(.100 + .038 * ramp(0, .17, x), .126 + .012 * ramp(.06, .17, x), rear); d = np.maximum(leg, waist)
    elif name == 'trunks': d = np.maximum(y - .125, (-.215 if sex == 'f' else -.168) - y)
    elif name == 'band': d = np.maximum(.300 - y, y - .450)   # Snug, to be worn below clothes.
    else:
        low, high, side = TUBES[name]; turn = np.abs(z - .015) / np.maximum(np.hypot(x, z - .015), 1e-6); d = np.maximum(low - y, y - (side + (high - side) * turn ** 1.5))
    return np.where((y > .62) | (y < -.25), 1., np.maximum(d, sleeve))

def normals(p, t):
    f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]); n = np.stack([np.bincount(t.ravel(), np.repeat(f[:, i], 3), len(p)) for i in range(3)], 1)
    return n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
class Around:
    """The average of every point's neighbours."""
    def __init__(s, t, n):
        e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); e = np.unique(np.concatenate([e, e[:, ::-1]]), axis=0); s.a, s.b = e.T; s.n = n; s.c = np.maximum(np.bincount(s.a, minlength=n), 1)
    def __call__(s, v): return np.stack([np.bincount(s.a, v[s.b, i], s.n) for i in range(v.shape[1])], 1) / s.c[:, None]
def clamp_to(v, most):
    r = np.linalg.norm(v, axis=1); return v * (most / np.maximum(r, np.maximum(most, 1e-12)))[:, None]

def rounded(p, n):
    """Halfway along edges of a round surface. The same as in app/src/fine.blood, so cloth lies on the skin as it is drawn."""
    d = p[:, 1] - p[:, 0]; u = (d * n[:, 1]).sum(1); v = -(d * n[:, 0]).sum(1); even = np.where(u * v > 0, np.sign(u) * np.minimum(np.abs(u), np.abs(v)), 0); m = n.sum(1); m /= np.maximum(np.linalg.norm(m, axis=1), 1e-9)[:, None]
    o = m * (.25 * even)[:, None]; most = .05 * np.linalg.norm(d, axis=1); return p.mean(1) + o * np.minimum(1, most / np.maximum(np.linalg.norm(o, axis=1), 1e-6))[:, None]
def finer(p, w, t, longest, inside):
    """Halves edges until none that `inside` allows is longer than this."""
    nor = normals(p, t)
    while True:
        e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1); e, back = np.unique(e, axis=0, return_inverse=True); back = back.ravel().reshape(3, -1).T
        cut = (np.linalg.norm(p[e[:, 0]] - p[e[:, 1]], axis=1) > longest) & inside(p[e]).any(1)
        if not cut.any(): return p, w, t
        new = np.full(len(e), -1); new[cut] = np.arange(cut.sum()) + len(p); p, w = np.concatenate([p, rounded(p[e[cut]], nor[e[cut]])]), np.concatenate([w, w[e[cut]].mean(1)]); k = nor[e[cut]].sum(1); nor = np.concatenate([nor, k / np.maximum(np.linalg.norm(k, axis=1), 1e-9)[:, None]]); out = [t[~cut[back].any(1)]]
        for (a, b, c), m in zip(t[cut[back].any(1)], new[back[cut[back].any(1)]]):
            n = (m >= 0).sum()
            if n == 3: out.append([[a, m[0], m[2]], [m[0], b, m[1]], [m[2], m[1], c], [m[0], m[1], m[2]]]); continue
            while m[0] < 0 or n == 2 and m[1] < 0: a, b, c, m = b, c, a, np.roll(m, -1)
            out.append([[a, m[0], c], [m[0], b, c]] if n == 1 else [[m[0], b, m[1]], [a, m[0], m[1]], [a, m[1], c]])
        t = np.concatenate([np.reshape(x, (-1, 3)) for x in out])

def spread(bones):
    w = np.zeros((len(bones), 32)); [np.add.at(w, (np.arange(len(bones)), bones[:, i]), bones[:, 4 + i] / 255.) for i in range(4)]; return w
def own_side(w, p):
    """The bones of an arm, 6 to 9 and 10 to 13, only move their own half of the trunk, and nothing in the middle."""
    w = w.copy(); w[:, 6:10] *= ramp(-.002, .050, -p[:, 0])[:, None]; w[:, 10:14] *= ramp(-.002, .050, p[:, 0])[:, None]; return w / np.maximum(w.sum(1, keepdims=True), 1e-9)
def calm(head, blob, at, t):
    """Thighs used to pull at the chest and the back, the left one at one point and the right one at the next, which tore the
    trunk down its middle in every step. Their share now ends at the waist, and what is left changes gradually."""
    if head.get('calm'): return
    _, first, same = np.unique(np.round(at * 20000).astype(np.int64), axis=0, return_index=True, return_inverse=True); same = same.ravel(); old = ints(blob, head['bones']); w = spread(old)[first]; y = at[first, 1]
    w[:, 14:22] *= 1 - ramp(.10, .22, y)[:, None]
    # Arms dragged the ribs and the small of the back along. Below the shoulders only what is mostly arm follows them.
    arm = w[:, [7, 8, 9, 11, 12, 13]].sum(1); low = 1 - ramp(.43, .53, y); less = 1 - low * .9 * (1 - ramp(.25, .65, arm)); w[:, [7, 8, 9, 11, 12, 13]] *= less[:, None]; w[:, [6, 10]] *= (1 - .5 * low * (1 - ramp(.25, .65, arm)))[:, None]; w /= np.maximum(w.sum(1, keepdims=True), 1e-9); near = Around(same[t], len(first)); much = (.5 * ramp(.08, .18, y) * ramp(.56, .50, y) * (w[:, 6:14].sum(1) < .3))[:, None]
    w = own_side(w, at[first])
    for _ in range(8): w = w + much * (near(w) - w)
    w = own_side(w, at[first])
    new = np.where((ramp(.08, .10, y) * ramp(.60, .56, y) > 0)[same][:, None], shares(w)[same], old); v = head['bones']; blob[v[0]:v[0] + v[1] * 8] = coded(new.astype('u1')); head['calm'] = True

class Body:
    def __init__(s, sex):
        s.sex = sex; s.head, s.blob = read('body_' + sex); h, b = s.head, s.blob; at = floats(b, h['at']); s.kind = ints(b, h['color'])[:, 3]
        t = ints(b, h['tris']).reshape(-1, 3); calm(h, b, at[:, :3], t); t = t[(s.kind[t] == 0).all(1)]; s.all_at, s.all_arm = at[:, :3], at[:, 3]
        _, first, same = np.unique(np.round(at[:, :3] * 20000).astype(np.int64), axis=0, return_index=True, return_inverse=True); same = same.ravel()
        t = same[t]; s.t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]; s.p = at[first, :3]; s.arm = at[first, 3]
        s.w = spread(ints(b, h['bones']))[first]
        s.p, both, s.t = finer(s.p, np.c_[s.w, s.arm], s.t, .010, lambda q: (q[..., 1] > -.25) & (q[..., 1] < .62) & (np.abs(q[..., 0]) < .22)); s.w, s.arm = both[:, :-1], both[:, -1]
        # Skin changes its bones abruptly down the middle of the body. Cloth has to move in one piece.
        near = Around(s.t, len(s.p)); s.w_cloth = s.w.copy()
        for _ in range(40): s.w_cloth = .5 * s.w_cloth + .5 * near(s.w_cloth)
        s.w_cloth = own_side(s.w_cloth, s.p); s.smooth = s.taut()
    def taut(s):
        """The skin as stretched cloth sees it: hollows are bridged and small shapes are lost."""
        p, near = s.p, Around(s.t, len(s.p)); x, y, z = p.T; much = np.where(s.arm < .35, ramp(-.25, -.20, y) * ramp(.52, .47, y), 0)[:, None]; n = normals(p, s.t); q = p.copy()
        for _ in range(160):
            q = q + .5 * much * (near(q) - q); d = q - p; out = (d * n).sum(1, keepdims=True); q = p + clamp_to(d, np.full(len(p), .011)) + n * np.maximum(-.0008 - out, 0) * much
        if s.sex == 'f':
            # A dome over the bust, fitted to the ring around it.
            u, v = np.abs(x) - .087, y - .385; r = np.hypot(u, v); ok = (s.arm < .3) & (z < -.06); M = lambda m: np.c_[np.ones(m.sum()), u[m], v[m], u[m] ** 2, u[m] * v[m], v[m] ** 2]
            ring = ok & (r > .022) & (r < .044); c = np.linalg.lstsq(M(ring), q[ring, 2], rcond=None)[0]; m = ok & (r < .040); q[m, 2] += (M(m) @ c - q[m, 2]) * ramp(.040, .026, r[m])
        for _ in range(12): q = q + .5 * much * (near(q) - q)
        if s.sex == 'f':
            # Knit pulled over the bust has no corners.
            bust = much * (ramp(.30, .335, y) * ramp(.47, .44, y) * ramp(.0, -.04, z))[:, None]
            for _ in range(24): q = q + .5 * bust * (near(q) - q)
        return q

def cut(b, name):
    """The part of the smoothed skin inside the edge: points, how deep inside they are, weights, and triangles."""
    d = edge(name, b.sex, b.p, b.arm); q, w, t = b.smooth.copy(), b.w_cloth, b.t
    # Cloth may only dip below the skin where the skin is left out.
    n = normals(b.p, t); low = np.maximum(.0008 - ((q - b.p) * n).sum(1), 0) * (1 - ramp(.022, .036, -d)); q += n * low[:, None]; n = normals(q, t); d = edge(name, b.sex, q, b.arm)
    # Points next to the edge move onto it, so no slivers are cut.
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); size = np.bincount(e.ravel(), np.repeat(np.linalg.norm(q[e[:, 0]] - q[e[:, 1]], axis=1), 2), len(q)) / np.maximum(np.bincount(e.ravel(), minlength=len(q)), 1)
    g = np.stack([(edge(name, b.sex, q + np.eye(3)[i] * .001, b.arm) - edge(name, b.sex, q - np.eye(3)[i] * .001, b.arm)) / .002 for i in range(3)], 1); g -= n * (g * n).sum(1, keepdims=True); gg = (g * g).sum(1)
    snap = (np.abs(d) < .33 * size) & (gg > .2); q[snap] -= g[snap] * (d[snap] / gg[snap])[:, None]; d = np.where(snap, 0., d)
    P, D, W, T, made = list(q), list(d), list(w), [], {}
    def between(i, j):
        k = (min(i, j), max(i, j))
        if k not in made: f = d[i] / (d[i] - d[j]); made[k] = len(P); P.append(q[i] + (q[j] - q[i]) * f); D.append(0.); W.append(w[i] + (w[j] - w[i]) * f)
        return made[k]
    for tri in t[(d[t] < 0).any(1)]:
        s = [int(i) for i in tri]; poly = []
        for i, j in zip(s, s[1:] + s[:1]):
            if d[i] <= 0: poly.append(i)
            if d[i] * d[j] < 0: poly.append(between(i, j))
        for k in range(1, len(poly) - 1): T.append([poly[0], poly[k], poly[k + 1]])
    T = np.array(T); used, T = np.unique(T, return_inverse=True); T = T.reshape(-1, 3); return np.array(P)[used], -np.array(D)[used], np.array(W)[used], T

def rims(t):
    """The open edges, in order around each hole."""
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); has = {(a, b) for a, b in e.tolist()}; after = {a: b for a, b in has if (b, a) not in has}; out = []
    while after:
        a, b = after.popitem(); ring = [a]
        while b != ring[0] and b in after: ring.append(b); b = after.pop(b)
        out.append(ring)
    return out
def even_rim(p, ring, rounds=12):
    for _ in range(rounds): q = p[ring]; p[ring] = q + .5 * ((np.roll(q, 1, 0) + np.roll(q, -1, 0)) / 2 - q)
def shell(q, depth, w, t):
    """Lifts cloth off the skin, and rolls every edge of it back in."""
    loops = [r for r in rims(t) if len(r) > 8]; [even_rim(q, r) for r in loops]; n = normals(q, t)
    for _ in range(3): a = Around(t, len(q))(n); n = n + a; n /= np.linalg.norm(n, axis=1)[:, None]
    P, D, W, T = [q + n * (CLOTH + .0006 * ramp(.011, .008, depth))[:, None]], [depth], [w], [t]; count = len(q)
    for ring in loops:
        r = np.array(ring); along = np.roll(q[r], -1, 0) - np.roll(q[r], 1, 0); out = np.cross(along, n[r]); out /= np.linalg.norm(out, axis=1)[:, None]; last = r
        for far, high in ((.75 * ROLL, .0024), (ROLL, .0014), (.75 * ROLL, .0003), (-.0030, -.0012)):
            k = np.arange(len(r)) + count; P.append(q[r] + out * far + n[r] * high); D.append(np.zeros(len(r))); W.append(w[r]); a, b = last, np.roll(last, -1); c, e = k, np.roll(k, -1)
            T += [np.stack([b, a, c], 1), np.stack([b, c, e], 1)]; count += len(r); last = k
    return [np.concatenate(x) for x in (P, D, W, T)]

TUBES = {'tube': (.258, .464, .452)}   # The bottom, the top in the middle, and the top below the arms.
HEM = .013      # How wide the bands along both ends are.
def tube(b, name):
    """A knitted tube. It is stretched around the chest, so it is flat wherever the body is hollow, and has nothing of the
    shapes below it. It is a mesh of its own, with ribs that run straight up and a folded band at both ends."""
    low, high, side = TUBES[name]; near = np.unique(b.t); near = near[(b.arm[near] < .22) & (b.p[near, 1] > low - .03) & (b.p[near, 1] < .50)]; p = b.p[near]; zc = .015
    ANG, LEV = 360, 64; ang = np.linspace(-np.pi, np.pi, ANG, endpoint=False); lev = np.linspace(low - .006, .472, LEV); far = np.zeros((LEV, ANG)); ray = np.c_[np.sin(ang), -np.cos(ang)]
    for i, y in enumerate(lev):
        # Cloth pulled around a slice of the body follows its convex hull.
        q = p[np.abs(p[:, 1] - y) < .007][:, [0, 2]] - [0, zc]; q = np.concatenate([q, q * [-1, 1]]); far[i] = hull_reach(q, ray)
    # Pulled up and down as well, it bridges what is below the bust, and it is even all over.
    top = far.copy()
    for _ in range(140):
        m = np.pad(far, ((1, 1), (0, 0)), mode='edge'); up = (m[:-2] + m[2:]) / 2; round_ = (np.roll(far, 1, 1) + np.roll(far, -1, 1)) / 2; far = np.maximum(far + .5 * (.5 * up + .5 * round_ - far), top)
    for _ in range(10): m = np.pad(far, ((1, 1), (0, 0)), mode='edge'); far = .5 * far + .125 * (m[:-2] + m[2:] + np.roll(far, 1, 1) + np.roll(far, -1, 1))
    # The bust of the packed body is flat in front and ends in a corner. Knit goes over it in one round line.
    from scipy.ndimage import gaussian_filter1d
    far = mix(far, gaussian_filter1d(gaussian_filter1d(far, 4.5, axis=0, mode='nearest'), 5, axis=1, mode='wrap'), ramp(.25, .55, np.cos(ang))[None])
    N = 168; a = np.linspace(-np.pi, np.pi, N, endpoint=False); crest = side + (high - side) * np.abs(np.cos(a)) ** 1.5
    # From inside the lower band, around its fold, up the outside, and around the upper one. Each: how far up, and how far out.
    end = [(.006, -.0004), (.0012, .0002), (0, .0012), (.0002, .0026), (.0015, .0036), (HEM - .0016, .0036), (HEM - .0004, .0030), (HEM + .0006, .0023)]; rows = [(0, u, o) for u, o in end]
    for f in np.linspace(0, 1, 34)[1:-1]: rows.append((f, HEM + .0006 + 0 * f, .0024))
    rows += [(1, -u, o) for u, o in end[::-1]]; P, D, W, V = [], [], [], []
    from scipy.ndimage import map_coordinates
    from scipy.spatial import cKDTree
    real = np.unique(b.t); real = real[(b.arm[real] < .3)]; tree = cKDTree(b.p[real]); wide = .145 * a
    for k, u, o in rows:
        y = low + u if k == 0 else crest + u if k == 1 else (low + u) + ((crest - u) - (low + u)) * k; y = np.broadcast_to(y, a.shape).astype(float)
        g = [(y - lev[0]) / (lev[1] - lev[0]), (a + np.pi) / (2 * np.pi) * ANG]; R = map_coordinates(np.c_[far, far[:, :2]], g, order=1, mode='nearest') + o + .0008
        q = np.c_[np.sin(a) * R, y, zc - np.cos(a) * R]; d, n = tree.query(q, 12); w = (b.w_cloth[real][n] / (d[..., None] + .004)).sum(1); P.append(q); W.append(own_side(w, q)); D.append(np.minimum(y - low, crest - y)); V.append(wide)
    M = len(rows); i, j = np.meshgrid(np.arange(M - 1), np.arange(N), indexing='ij'); i, j = i.ravel(), j.ravel(); e = (j + 1) % N; T = np.concatenate([np.stack([i * N + j, i * N + e, (i + 1) * N + j], 1), np.stack([i * N + e, (i + 1) * N + e, (i + 1) * N + j], 1)])
    # Knit passes a pull on to what is around it.
    from scipy.ndimage import gaussian_filter1d
    W = np.array(W); up = ramp(low + .02, low + .11, np.array(P)[:, :, 1])[:, :, None]; W = list(W + (gaussian_filter1d(gaussian_filter1d(W, 9, axis=1, mode='wrap'), 4, axis=0, mode='nearest') - W) * up)
    # Around the chest it follows neither the arms nor, above the waist, the hips. With those a point would need more than four
    # bones, and where one takes over from another there was a corner below the bust.
    W = np.array(W); high_up = np.array(P)[:, :, 1]; front = ramp(.470, .375, high_up)
    for k in (7, 8, 9, 11, 12, 13): W[:, :, 2] += W[:, :, k] * front; W[:, :, k] *= 1 - front
    hips = W[:, :, 0] * ramp(.285, .335, high_up); W[:, :, 1] += hips; W[:, :, 0] -= hips; W = list(W)
    P, D, W, V = [np.concatenate(x) for x in (P, D, W, V)]; f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); m = P[T].mean(1) - [0, 0, zc]; m[:, 1] = 0
    if (f * m).sum() < 0: T = T[:, ::-1]
    return P, D, W, T
def hull_reach(q, ray):
    """How far the convex hull around the points reaches along each ray from the middle."""
    from scipy.spatial import ConvexHull
    e = ConvexHull(q).equations; s = ray @ e[:, :2].T; return np.where(s > 1e-6, -e[:, 2] / np.where(s > 1e-6, s, 1), 9.).min(1)

def shares(w):
    """The four strongest bones. All lose as much as the fifth has, so a bone never comes or goes at once from one point to the next."""
    w = np.maximum(w - np.sort(w, 1)[:, -5:-4], 0); o = np.argsort(-w, 1)[:, :4]; s = np.take_along_axis(w, o, 1); s /= s.sum(1, keepdims=True); k = np.floor(s * 255).astype(int); k[:, 0] += 255 - k.sum(1); return np.c_[np.where(k > 0, o, 0), k].astype('u1')
def save(name, sex, p, depth, w, t):
    assert len(p) < 65536; v = np.c_[p, depth, .145 * np.arctan2(np.abs(p[:, 0]), .015 - p[:, 2]), np.ones(len(p))]; lo, span = v.min(0), np.ptp(v, 0); q = np.round((v - lo) / np.where(span > 0, span, 1) * 65535).astype('u2'); blob = b''; head = {'name': name}
    def view(a, kind): nonlocal blob; at = len(blob); blob += coded(a); blob += b'\0' * (-len(blob) % 4); return [at, len(a), kind, a.shape[1]]
    R = lambda x: [round(float(i), 7) for i in x]
    head['verts'] = {'q': view(q, 'u2'), 'lo': R(lo), 'span': R(span)}; head['drape'] = {'q': view(q[:, :3], 'u2'), 'lo': R(lo[:3]), 'span': R(span[:3])}
    head['tris'] = view(t.astype('u2'), 'u2'); head['bones'] = view(shares(w), 'u1'); write(f'{name}_{sex}', head, blob)

def bake(sex):
    b = Body(sex); hidden = ints(b.blob, b.head['hidden'])[:, 0]; b.head['garments'] = [g for g in b.head['garments'] if g['name'] not in BITS]
    for name in MADE[sex]:
        p, depth, w, t = tube(b, name) if name in TUBES else shell(*cut(b, name)); save(name, sex, p, depth, w, t)
        bit = BITS[name]; inside = (b.kind == 0) & (edge(name, sex, b.all_at, b.all_arm) < -COVER); hidden = (hidden & ~(1 << bit)) | (inside.astype(np.int64) << bit)
        b.head['garments'].append({'name': name, 'slot': 'under', 'fabric': 1, 'bit': bit, 'hem': round(float(p[:, 1].min()), 4), 'moving': False}); print(f'{name}_{sex}: {len(p)} points, {len(t)} triangles, covers {inside.sum()} points')
    # The skin in front of the belly was left out below a shirt that does not reach down to it, which showed as black holes.
    for g in b.head['garments']:
        if g['slot'] == 'bottom': hidden = np.where((b.kind == 0) & (b.all_at[:, 1] > .085), hidden & ~(1 << g['bit']), hidden)   # Nor above a waistband.
        if g['name'] == 'shirt': hidden = np.where((b.kind == 0) & (b.all_arm < .5) & (b.all_at[:, 1] < .18), hidden & ~(1 << g['bit']), hidden)   # Higher up it would show through when she walks.
    v = b.head['hidden']; b.blob[v[0]:v[0] + v[1] * 4] = coded(hidden.astype('u4')[:, None]); write('body_' + sex, b.head, b.blob)
    h, blob = read('tank_' + sex); calm(h, blob, floats(blob, h['verts'])[:, :3], ints(blob, h['tris'])); write('tank_' + sex, h, blob)

if __name__ == '__main__':
    from multiprocessing import Pool
    with Pool(2) as p: p.map(bake, MADE)
