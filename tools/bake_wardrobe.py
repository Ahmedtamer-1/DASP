#!/usr/bin/env python3
"""Fits the punk wardrobe and the silver to the packed bodies, as garments with their own colours.

Usage: bake_wardrobe.py PACK_DIR MODELS_DIR [NAME ...]

MODELS_DIR holds NAME/m.glb for every downloaded model (see tools/characters/CLOTHES.md for where they are from) and
veil.obj, which tools/veil makes. Writes NAME_SEX.bin.gz next to the bodies and the pictures into ../tex. Every garment is laid
over a body bone by bone, pushed out of the skin, and takes its bones from the skin below it.
"""
import io, json, os, struct, sys
import numpy as np
from PIL import Image, ImageFilter
from scipy.spatial import cKDTree, ConvexHull
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.ndimage import gaussian_filter, gaussian_filter1d
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_args, sys.argv = sys.argv, sys.argv[:2]   # The other tool takes its second argument for the place to write to.
import bake_underwear as U
sys.argv = _args
from bake_underwear import ramp, mix

PACK, MODELS = sys.argv[1:3]; TEX = os.path.join(PACK, '..', 'tex')
# The bits say which skin a garment covers. The three tops have those that belonged to hair, which hides none, and they are written
# here. Two garments that are never worn together can share one: the others have that of a garment much like them. Silver has none.
MADE = {'rock': ('top', 25), 'gambeson': ('top', 26), 'corset': ('top', 27), 'plaid': ('bottom', 3), 'leathers': ('bottom', 12), 'laced': ('shoes', 9),
        'collar': ('neck', 0), 'crosses': ('neck', 0), 'skull': ('ring', 0), 'celtic': ('ring', 0), 'veil': ('eyes', 0)}
FILES = {'rock': 'jacket', 'plaid': 'skirt', 'leathers': 'pants', 'laced': 'boots', 'crosses': 'chain'}
KIND = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}; WIDE = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}

def glb(name, leave=()):
    """The parts of a model with the turns of its nodes applied, and its materials. Models look to +z, our bodies to -z."""
    b = open(f'{MODELS}/{name}/m.glb', 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; g = json.loads(b[20:20 + n]); B = b[28 + n:]; out = []
    def numbers(i):
        a = g['accessors'][i]; v = g['bufferViews'][a['bufferView']]; d = np.dtype(KIND[a['componentType']]); c = WIDE[a['type']]
        return np.ndarray((a['count'], c), d, B, v.get('byteOffset', 0) + a.get('byteOffset', 0), (v.get('byteStride', d.itemsize * c), d.itemsize)).copy()
    def walk(i, M):
        q = g['nodes'][i]; m = np.eye(4)
        if 'matrix' in q: m = np.array(q['matrix']).reshape(4, 4).T
        else:
            x, y, z, w = q.get('rotation', [0, 0, 0, 1]); m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(q.get('scale', [1, 1, 1])); m[:3, 3] = q.get('translation', [0, 0, 0])
        M = M @ m
        if 'mesh' in q and not any(s in g['meshes'][q['mesh']].get('name', '') for s in leave):
            for p in g['meshes'][q['mesh']]['primitives']:
                a = p['attributes']; t = numbers(p['indices']).reshape(-1, 3).astype(int); at = numbers(a['POSITION']) @ M[:3, :3].T + M[:3, 3]
                t = t[:, ::-1] if np.linalg.det(M[:3, :3]) < 0 else t; nor = numbers(a['NORMAL']) @ np.linalg.inv(M[:3, :3]) if 'NORMAL' in a else U.normals(at, t)
                out.append([at * [-1, 1, -1], nor * [-1, 1, -1] / np.maximum(np.linalg.norm(nor, axis=1), 1e-9)[:, None], numbers(a['TEXCOORD_0']).astype(float), t, p.get('material', 0)])
        for c in q.get('children', []): walk(c, M)
    for i in g['scenes'][g.get('scene', 0)]['nodes']: walk(i, np.eye(4))
    def picture(t, mode):
        if t is None: return None
        v = g['bufferViews'][g['images'][g['textures'][t['index']]['source']]['bufferView']]; o = v.get('byteOffset', 0); return Image.open(io.BytesIO(B[o:o + v['byteLength']])).convert(mode)
    mats = []
    for m in g.get('materials', []):
        r = m.get('pbrMetallicRoughness', {}); mats.append(dict(base=picture(r.get('baseColorTexture'), 'RGBA'), mr=picture(r.get('metallicRoughnessTexture'), 'RGB'), n=picture(m.get('normalTexture'), 'RGB'), f=np.array(r.get('baseColorFactor', [1, 1, 1, 1]), float), metal=r.get('metallicFactor', 1), rough=r.get('roughnessFactor', 1)))
    return out, mats
def sheets(m, size, tiles=1):
    """Colour, and the second picture: where the surface leans, how rough it is, and whether it is metal. 0 to 1."""
    w, h = size; get = lambda i, mode, empty: np.tile(np.array(empty, 'f4'), (h, w, 1)) if i is None else np.tile(np.array(i.resize((w, h // tiles), Image.LANCZOS), 'f4') / 255, (tiles, 1, 1))[:h]
    c = get(m['base'], 'RGBA', [1, 1, 1, 1]); c[..., :3] *= m['f'][:3].clip(0, 1) ** .4545; r = get(m['mr'], 'RGB', [1, 1, 1]); n = get(m['n'], 'RGB', [.502, .502, 1]); return c, np.stack([n[..., 0], n[..., 1], (r[..., 1] * m['rough']).clip(.05, 1), r[..., 2] * m['metal']], -1)
def store(name, c, k):
    for s, a in (('', c), ('_n', k)): Image.fromarray((a.clip(0, 1) * 255 + .5).astype('u1'), 'RGBA').save(f'{TEX}/{name}{s}.webp', quality=92, method=5, exact=True, alpha_quality=100)
def luma(c): return c[..., :3] @ np.array([.3, .59, .11])

def join(parts):
    """One mesh. Points that only differ in nothing are merged."""
    o, P, N, T, I = 0, [], [], [], []
    for p, n, uv, t, _ in parts: P.append(p); N.append(n); T.append(uv); I.append(t + o); o += len(p)
    p, n, uv, t = [np.concatenate(x) for x in (P, N, T, I)]; size = np.ptp(p, 0).max(); _, first, same = np.unique(np.c_[np.round(p / size * 1e5), np.round(n * 50), np.round(uv * 8192)].astype(np.int64), axis=0, return_index=True, return_inverse=True)
    t = same.ravel()[t]; return p[first], n[first], uv[first], t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]

def finer(mesh, longest):
    """Halves long edges, so that large flat pieces can follow a round body. Both sides of a seam are cut in the same places."""
    p, n, uv, t = mesh; kept, U.rounded = U.rounded, lambda p, n: p.mean(1)
    try: p, w, t = U.finer(p, np.c_[n, uv], t, longest, lambda q: np.ones(q.shape[:-1], bool))
    finally: U.rounded = kept
    n = w[:, :3]; return p, n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None], w[:, 3:], t
class Cloth:
    def __init__(s, p, n, uv, t):
        s.p, s.uv, s.t = p, uv, t; size = np.ptp(p, 0).max(); _, s.place = np.unique(np.round(p / size * 5e4).astype(np.int64), axis=0, return_inverse=True); s.place = s.place.ravel()
        _, s.crease = np.unique(np.c_[s.place, np.round(n * 20)].astype(np.int64), axis=0, return_inverse=True); s.crease = s.crease.ravel()
        a = s.place[t]; m = s.place.max() + 1; s.part = connected_components(coo_matrix((np.ones(a.size), (a.ravel(), np.roll(a, 1, 1).ravel())), (m, m)), False)[1][s.place]; s.src = p.copy(); s.near = None
    def round_about(s, k=14):
        """Every point's neighbours as the model was made, also those on other parts: studs stay on their leather."""
        q = np.zeros((s.place.max() + 1, 3)); q[s.place] = s.src; s.q = q; k = min(k, len(q)); d, i = cKDTree(q).query(q, k); w = np.exp(-(d / (d[:, -1:] * .6 + 1e-9)) ** 2); s.near = (i, w / w.sum(1, keepdims=True))
    def calm(s, v, rounds):
        i, w = s.near
        for _ in range(rounds): v = (v[i] * w[..., None]).sum(1)
        return v
    def normals(s):
        f = np.cross(s.p[s.t[:, 1]] - s.p[s.t[:, 0]], s.p[s.t[:, 2]] - s.p[s.t[:, 0]]); m = s.crease.max() + 1; n = np.stack([np.bincount(s.crease[s.t].ravel(), np.repeat(f[:, i], 3), m) for i in range(3)], 1)[s.crease]; return n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]

def turn(a, b):
    """The least turn that takes one direction to another."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b); v = np.cross(a, b); k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + k + k @ k / (1 + a @ b)
class Limb:
    """Takes what lies along one stretch of a limb of the model to the same stretch of the body."""
    def __init__(s, a, b, A, B, wide): s.a, s.b = np.array(a, float), np.array(b, float); s.A, s.B = np.array(A, float), np.array(B, float); s.R = turn(s.b - s.a, s.B - s.A); d = s.b - s.a; s.l = np.linalg.norm(d); s.d = d / s.l; s.long = np.linalg.norm(s.B - s.A) / s.l; s.wide = wide
    def along(s, p): return (p - s.a) @ s.d / s.l
    def __call__(s, p): u = ((p - s.a) @ s.d)[:, None]; r = p - s.a - u * s.d; return s.A + (r * s.wide + u * s.d * s.long) @ s.R.T
def bend(p, first, second):
    """Two stretches that meet at a joint, blended around it."""
    k = ramp(.82, 1.18, first.along(p))[:, None]; return first(p) * (1 - k) + second(p) * k

J = {'f': dict(shoulder=(.158, .507, .076), elbow=(.205, .294, .074), wrist=(.280, .042, .024), hip=(.099, .097, .060), knee=(.132, -.361, .044), ankle=(.195, -.798, .032)),
     'm': dict(shoulder=(.171, .508, .078), elbow=(.198, .306, .074), wrist=(.247, .045, .023), hip=(.090, .094, .035), knee=(.133, -.368, .040), ankle=(.195, -.798, .032))}
def mirrored(p, f):
    """Runs `f` on the right half, and on the left one as if it were the right."""
    s = np.where(p[:, 0] < 0, -1., 1.)[:, None] * [1, 0, 0] + [0, 1, 1]; return f(p * s) * s

class Skin:
    """The body by limbs, so a sleeve is never pushed away by the chest beside it."""
    def __init__(s, sex):
        s.sex = sex; b = s.body = U.Body(sex); s.n = U.normals(b.p, b.t); w = b.w; s.near = U.Around(b.t, len(b.p)); arm = w[:, [7, 8, 9, 11, 12, 13]].sum(1); x = b.p[:, 0]
        s.sets = {'trunk': arm < .55, 'arm+': (arm > .35) & (x > 0), 'arm-': (arm > .35) & (x < 0), 'leg+': (arm < .3) & (x > -.004), 'leg-': (arm < .3) & (x < .004), 'all': np.ones(len(x), bool)}; real = np.linalg.norm(s.n, axis=1) > .5; s.sets = {k: v & real for k, v in s.sets.items()}; s.trees = {k: (cKDTree(b.p[m]), np.flatnonzero(m)) for k, m in s.sets.items()}
    def below(s, p, which):
        """How far points are above the skin, the way out, and the bones of the skin there."""
        d, n, w = np.zeros(len(p)), np.zeros((len(p), 3)), np.zeros((len(p), 32))
        for name in np.unique(which):
            m = which == name; tree, of = s.trees[name]; far, i = tree.query(p[m], 4); i = of[i]; k = 1 / (far + 1e-4) ** 2; k /= k.sum(1, keepdims=True); N = (s.n[i] * k[..., None]).sum(1); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
            d[m] = (((p[m][:, None] - s.body.p[i]) * s.n[i]).sum(2) * k).sum(1); n[m] = N; w[m] = (s.body.w[i] * k[..., None]).sum(1)
        return d, n, w

def fit(c, skin, which, low=.004, high=None, rounds=6, soft=12, keep=.045, thin=None, press=None, stiff=5):
    """Pushes a garment out of the skin, and where `high` is given also onto it, without losing its folds. Where `press` says so, it is flattened. What is `stiff` bridges hollows. Small hard parts go along
    as they are. Returns the weights."""
    c.round_about(); m = len(c.q); one = np.zeros(m, int); one[c.place] = np.arange(len(c.p)); P = c.p[one]; W = which[one]; low = np.broadcast_to(low, len(c.p))[one]; least = low if thin is None else np.where(thin(P), .0012, low); high = None if high is None else np.broadcast_to(high, len(c.p))[one]
    for r in range(rounds):
        d, n, _ = skin.below(P, W); push = np.maximum(least - d, 0)
        if high is not None: push = np.where(d > high, (high - d) * .6, push)
        v = n * push[:, None]; v = np.where(push[:, None] > 0, np.maximum(0, 1) * v, v); s = c.calm(v, stiff if r < rounds - 1 else 2); out = (s * n).sum(1); P = P + s + n * np.maximum(push - out, 0)[:, None] * (push > 0)[:, None] * (.6 if r < rounds - 1 else 1)
    if press is not None: d, n, _ = skin.below(P, W); P = P - n * (press(P) * np.maximum(d - .002, 0) * .88)[:, None]
    d, n, w = skin.below(P, W); w = c.calm(w, soft); moved = P[c.place]; part = c.part
    for k in np.unique(part):
        m_ = part == k; size = np.ptp(moved[m_], 0).max()
        if size < keep and m_.sum() > 3:   # A buckle, a stud, or a pull.
            a, b = c.p[m_], moved[m_]; ca, cb = a.mean(0), b.mean(0); u, _, v = np.linalg.svd((a - ca).T @ (b - cb)); R = (u @ np.diag([1, 1, np.linalg.det(u @ v)]) @ v).T; moved[m_] = (a - ca) @ R.T + cb; places = np.unique(c.place[m_]); w[places] = w[places].mean(0)
    c.p = moved; return U.own_side(w, P)[c.place]

def hang_straight(c, trunk, much=.9):
    """Heavy cloth does not follow the chest. It spans from side to side, and falls straight from where it reaches out most."""
    p = c.p; x, y, z = p[:, 0], p[:, 1], p[:, 2] - .03; a, r = np.arctan2(x, -z), np.hypot(x, z); turns = np.linspace(-np.pi, np.pi, 145); rows = np.arange(.04, .50, .010); on = trunk > .9; ray = np.c_[np.sin(turns), -np.cos(turns)]; R, H = [], []
    for v in rows:
        m = on & (np.abs(y - v) < .008); q = np.c_[x[m], z[m]]; e = ConvexHull(q).equations; s = ray @ e[:, :2].T; H.append(np.where(s > 1e-6, -e[:, 2] / np.where(s > 1e-6, s, 1), 9).min(1)); g = np.abs((a[m][None] - turns[:, None] + np.pi) % (2 * np.pi) - np.pi) < .06; R.append(np.where(g, r[m][None], 0).max(1))
    R, H = np.array(R), np.array(H); R = np.where(R < .05, H, R); far = H.copy(); front = ramp(.3, .8, np.cos(turns))
    for i in range(len(rows) - 2, -1, -1): far[i] = np.maximum(far[i], mix(far[i], far[i + 1] - .0024, front))   # A quarter of a millimetre in for each down.
    more = gaussian_filter((far - R).clip(0, .045), (1.6, 2.0), mode=('nearest', 'wrap')); from scipy.ndimage import map_coordinates
    add = map_coordinates(more, [((y - rows[0]) / .010).clip(0, len(rows) - 1), (a + np.pi) / (2 * np.pi) * 144], order=1) * ramp(.49, .44, y) * ramp(-.06, .05, y) * trunk * much; k = (add / np.maximum(r, .02))[:, None]; c.p = p + np.c_[x, 0 * y, z] * k
def write(name, sex, c, w, slot, bit, tex):
    """Keeps its own normals, which know where a model has hard edges."""
    assert len(c.p) < 65536, len(c.p); arm = w[:, [7, 8, 9, 11, 12, 13]].sum(1).clip(0, 1); v = np.c_[c.p, c.uv[:, 0], 1 - c.uv[:, 1], arm]; blob = b''; head = {'name': name}
    def view(a, kind): nonlocal blob; at = len(blob); blob += U.coded(a); blob += b'\0' * (-len(blob) % 4); return [at, len(a), kind, a.shape[1]]
    def floats(x): lo, span = x.min(0), np.ptp(x, 0); q = np.round((x - lo) / np.where(span > 0, span, 1) * 65535).astype('u2'); R = lambda y: [round(float(i), 7) for i in y]; return {'q': view(q, 'u2'), 'lo': R(lo), 'span': R(span)}
    head['verts'] = floats(v); head['drape'] = floats(c.p); head['normals'] = floats(c.normals()); head['tris'] = view(c.t.astype('u2'), 'u2'); head['bones'] = view(U.shares(w), 'u1'); U.write(f'{name}_{sex}', head, blob)
    return {'name': name, 'slot': slot, 'fabric': 7, 'bit': bit, 'hem': round(float(c.p[:, 1].min()), 4), 'tex': tex, 'moving': False}

# The pictures.
def without(a, mask, wide=9):
    """Fills what is masked with what lies around it, and gives it the same grain."""
    keep = (~mask).astype('f4'); out = a.copy()
    for s in (2, 4, wide, 30): w = gaussian_filter(keep, s); far = np.stack([gaussian_filter(a[..., i] * keep, s) for i in range(a.shape[2])], -1) / np.maximum(w, 1e-5)[..., None]; out = np.where((mask & (w > .12))[..., None] & (out == a), far, out) if s > 2 else np.where((mask & (w > .3))[..., None], far, a)
    return out + mask[..., None] * np.random.default_rng(3).normal(size=a.shape[:2])[..., None] * .006
def thorns(u, v):
    """How far it is to the drawing on the jacket's back: a long cross in a ring of thorns. The ring has the radius 1."""
    r, a = np.hypot(u, v), np.arctan2(u, v); k = 14; d = np.abs(r - 1 - .035 * np.sin(a * 5)) - .045; d = np.minimum(d, np.abs(r - 1 + .045 * np.sin(a * 5 + .6)) - .030)
    for i in range(k):
        b = i * 2 * np.pi / k; x, y = np.sin(b), np.cos(b); way = 1 if i % 3 else -1; t = ((u * x + v * y) - 1) * way; side = np.abs(u * y - v * x + .10 * t * (-1) ** i); long = .30 + .08 * (i % 2); d = np.minimum(d, np.where((t > 0) & (t < long), side - .055 * (1 - t / long), 9))
    arm = lambda x, y, n, far: np.maximum(np.abs(x) - (.045 + .13 * np.clip(np.abs(y) / far, 0, 1) ** 2.2), np.abs(y) - far - .10 * (1 - np.abs(x) / .18)); return np.minimum(d, np.minimum(np.where(v > .22, arm(u, v - .22, 0, .50), arm(u, v - .22, 0, 1.15)), arm(v - .22, u, 0, .52)))
def pins(C):
    """Pins of our own in the place of those with the names of bands. The picture is upside down."""
    Y, X = np.mgrid[0:512, 0:512].astype('f4'); paint_ = lambda d, c: C[1024:1536, :512].__setitem__((Ellipsis, slice(0, 3)), mix(C[1024:1536, :512, :3], np.array(c), (.5 - d)[..., None].clip(0, 1)))
    def pin(x, y, r, ground, rim): paint_(np.hypot(X - x, Y - y) - r, rim); paint_(np.hypot(X - x, Y - y) - r * .92, ground); return (X - x) / r, -(Y - y) / r * -1
    u, v = pin(142, 146, 138, (.05, .05, .055), (.66, .60, .48)); paint_(thorns(u / .56, v / .56 + .05) * .56 * 138, (.86, .84, .78))
    u, v = pin(406, 103, 96, (.80, .79, .75), (.15, .14, .14)); paint_(np.maximum(np.hypot(u, v) - .62, .55 - np.hypot(u - .28, v - .10)) * 96, (.06, .06, .07))   # A moon.
    u, v = pin(300, 296, 57, (.62, .05, .06), (.35, .03, .04)); z = np.minimum(np.maximum(np.abs(u - .22 * v + .02 + .10) - .16, np.abs(v - .32) - .38), np.maximum(np.abs(u - .22 * v - .12) - .16, np.abs(v + .32) - .38)); paint_(z * 57, (.05, .04, .04))   # Lightning.
    u, v = pin(64, 344, 53, (.05, .05, .055), (.30, .30, .32)); a = np.arctan2(u, v); paint_((np.hypot(u, v) * np.cos((a + np.pi / 5) % (2 * np.pi / 5) - np.pi / 5) / np.cos(np.pi / 5) * (1 + 1.1 * np.abs(((a / (2 * np.pi / 5)) + .5) % 1 - .5) * 2) - .72) * 40, (.78, .10, .12))   # A star.
    u, v = pin(325, 426, 68, (.05, .05, .055), (.62, .62, .64)); q, w = (u + v) * .7071, (u - v) * .7071; paint_(np.minimum(np.maximum(np.abs(q) - .09, np.abs(w) - .68), np.maximum(np.abs(w) - .09, np.abs(q) - .68)) * 68, (.84, .83, .80))   # Two bones.
def paint_rock():
    parts, mats = glb('jacket'); C = np.zeros((2048, 2048, 4), 'f4'); K = np.zeros((2048, 2048, 4), 'f4'); room = {0: (0, 0, 1024, 1024, 1), 1: (1024, 0, 1024, 1024, 1), 2: (0, 1024, 512, 512, 1), 3: (1024, 1024, 128, 1012, 12), 4: (512, 1024, 256, 256, 1)}; out = []
    for m, (x, y, w, h, n) in room.items(): c, k = sheets(mats[m], (w, h // n * n), n); C[y:y + c.shape[0], x:x + w] = c; K[y:y + c.shape[0], x:x + w] = k
    for p in parts:
        x, y, w, h, n = room[p[4]]; uv = p[2].copy(); h = h // n * n
        if n > 1: uv[:, 1] -= np.floor(uv[:, 1].min())
        elif uv.min() < -.01 or uv.max() > 1.01: uv %= 1
        uv[:, 1] /= n; uv = uv.clip(.5 / w, 1 - .5 / w); out.append([p[0], p[1], np.c_[(x + uv[:, 0] * w) / 2048, (y + uv[:, 1] * h) / 2048], p[3], 0])
    # The model had the marks of bands on its leather. They are taken off, and the back gets a drawing of our own.
    l = luma(C[:1024, :1024]); mark = gaussian_filter((l > gaussian_filter(np.minimum(l, .2), 12) + .05).astype('f4'), 2.2) > .06; room_ = np.zeros_like(mark)
    for x0, y0, x1, y1 in ((165, 150, 292, 292), (262, 190, 405, 352), (145, 622, 204, 688), (44, 592, 82, 638), (584, 578, 678, 630), (154, 862, 218, 920), (642, 778, 700, 840), (484, 808, 522, 854), (670, 4, 710, 40), (78, 100, 158, 222)): room_[y0:y1, x0:x1] = True
    mark &= room_; C[:1024, :1024, :3] = without(C[:1024, :1024, :3], mark); K[:1024, :1024, :3] = without(K[:1024, :1024, :3], mark); pins(C)
    # The leather was brown. Worn edges stay a little warm.
    l = C[:1024, :1024, :3]; g = luma(l)[..., None]; C[:1024, :1024, :3] = (g * .80 + l * .20) * .62; K[:1024, :1024, 2] = (K[:1024, :1024, 2] * .62).clip(.24, 1); C[..., 3] = np.where(C[..., 3] < .5, 0, 1); C[:, :1024, 3][:1536] = 1
    Y, X = np.mgrid[0:1024, 0:1024].astype('f4'); X -= 236; Y -= 224; e, up = np.array([.65, -.76]), np.array([.76, .65]); u, v = (X * e[0] + Y * e[1]) / 50, (X * up[0] + Y * up[1]) / 50; ink = (.5 - thorns(u, v) * 50 / 1.1).clip(0, 1); dice = np.random.default_rng(5); worn = ramp(-3.0, -1.5, (lambda g: g / g.std())(gaussian_filter(dice.normal(size=ink.shape), 1.3)) + .6 * (lambda g: g / g.std())(gaussian_filter(dice.normal(size=ink.shape), 5)))
    ink = (ink * worn * .85)[..., None]; C[:1024, :1024, :3] = mix(C[:1024, :1024, :3], np.array([.62, .60, .55]), ink); K[:1024, :1024, 2:3] = mix(K[:1024, :1024, 2:3], .72, ink); store('rock', C, K); return join(out)
def paint(name, change=None, size=None, leave=()):
    parts, mats = glb(FILES.get(name, name), leave); m = mats[parts[0][4]]; c, k = sheets(m, size or (m['base'] or m['mr']).size)
    if change: c, k = change(c, k)
    store(name, c, k); return join([[p, n, uv % 1 if uv.min() < -.02 or uv.max() > 1.02 else uv, t, 0] for p, n, uv, t, _ in parts])
def black(c, k): g = luma(c)[..., None]; c[..., :3] = (g / g.mean()) ** 1.25 * .165 + .012; k[..., 2] = (k[..., 2] * .85).clip(.42, .8); k[..., 3] = 0; c[..., 3] = 1; return c, k
def soot(c, k):
    """Linen goes to charcoal. What is red turns to wine, and leather and iron get darker."""
    g = luma(c)[..., None]; red = ramp(.10, .25, c[..., 0] - c[..., 1])[..., None]; cloth = (g / .62) * np.array([.245, .235, .250]); c[..., :3] = mix(cloth, c[..., :3] * [.62, .42, .50], red); c[..., 3] = 1; return c, k
def night(c, k):
    """Blue brocade goes to black on deep plum."""
    b = ramp(.03, .15, c[..., 2] - c[..., 0])[..., None]; g = c[..., 2:3]; c[..., :3] = mix(c[..., :3], g * np.array([.44, .15, .26]), b); c[..., 3] = 1; return c, k
def old(c, k): c[..., :3] = c[..., :3] ** 1.15 * .95; k[..., 2] = k[..., 2].clip(.22, 1); c[..., 3] = 1; return c, k
def silver(c, k):
    g = luma(c)[..., None]; c[..., :3] = (.20 + .72 * (g / np.percentile(g, 97)).clip(0, 1) ** 1.2) * np.array([1., .985, .95]); c[..., 3] = 1; k[..., 3] = 1; k[..., 2] = (k[..., 2] * .8).clip(.18, .55); return c, k
def steel(c, k): c[..., 3] = 1; k[..., 2] = k[..., 2].clip(.2, .8); return c, k
def solid(c, k): c[..., 3] = np.where(c[..., 3] < .4, 0, 1); return c, k

# The garments.
def rock(mesh, skin):
    p, n, uv, t = mesh; s = .27; p = p * s; sex = skin.sex; j = J[sex]; k = {'f': .835, 'm': .90}[sex]; a, e, w = (.170, .555, -.010), (.275, .300, .012), (.385, .035, -.030); arm = p.copy()
    upper, lower = Limb(a, e, j['shoulder'], j['elbow'], k), Limb(e, w, j['elbow'], j['wrist'], k); arm = mirrored(p, lambda q: bend(q, upper, lower)); mid = (p - [0, .555, -.010]) * k + [0, j['shoulder'][1] + .004, .062]
    x = np.abs(p[:, 0]); line = .190 + (.56 - p[:, 1]) * .10; on = ramp(line - .025, line + .030, x) * ramp(.12, .16, x); c = Cloth(mid * (1 - on[:, None]) + arm * on[:, None], n, uv, t); c.src = p; return c, np.where(on < .5, 'trunk', np.where(p[:, 0] > 0, 'arm+', 'arm-')), dict(low=np.where(on > .3, .0085, .007), soft=3, stiff=40, rounds=10)
def gambeson(mesh, skin):
    p, n, uv, t = mesh; p = p * .01; sex = skin.sex; j = J[sex]; k = {'f': .80, 'm': .86}[sex]; a, e, w = (.190, 1.555, .035), (.325, 1.270, .060), (.452, 1.010, .010)
    upper, lower = Limb(a, e, j['shoulder'], j['elbow'], k * .9), Limb(e, w, j['elbow'], j['wrist'], k * .9); arm = mirrored(p, lambda q: bend(q, upper, lower)); mid = (p - [0, 1.555, .035]) * [k, k, k * .92] + [0, j['shoulder'][1], .066]
    x = np.abs(p[:, 0]); line = .185 + (1.55 - p[:, 1]).clip(0, 1) * .18; on = ramp(line - .02, line + .03, x) * ramp(.95, 1.02, p[:, 1]); c = Cloth(mid * (1 - on[:, None]) + arm * on[:, None], n, uv, t); c.src = p; return c, np.where(on < .5, 'trunk', np.where(p[:, 0] > 0, 'arm+', 'arm-')), dict(low=np.where(on > .3, .0085, mix(.019, .008, ramp(.08, .20, c.p[:, 1]))), soft=3, stiff=30, rounds=9)
def corset(mesh, skin):
    p, n, uv, t = mesh; kx, ky, lift, back = {'f': (.70, .70, .235, .026), 'm': (.82, .74, .215, .030)}[skin.sex]; q = (p - [0, .285, 0]) * [kx, ky, kx * .96] + [0, lift, back]; c = Cloth(q, n, uv, t); c.src = p; return c, np.full(len(p), 'trunk'), dict(low=mix(.0085, .0032, ramp(.16, .23, q[:, 1])), high=.016, rounds=8, soft=10)
def plaid(mesh, skin):
    p, n, uv, t = mesh; p = p * .01; top, k = {'f': (.205, 1.36), 'm': (.175, 1.50)}[skin.sex]; low = (1.043 - p[:, 1]).clip(0, 1); wide = k * (1 + .12 * ramp(0, .12, low)); q = np.c_[p[:, 0] * wide, top - low * 1.30, (p[:, 2] + .033) * wide + .026 + .034 * ramp(0, .14, low)]; c = Cloth(q, n, uv, t); c.src = p
    wrap = np.isin(c.part, [k for k in np.unique(c.part) if p[c.part == k, 0].max() < .009 and np.ptp(p[c.part == k, 0]) > .10])   # Black cloth that is wrapped around one leg alone.
    return c, np.where(wrap, 'leg-', 'trunk'), dict(low=.006, high=np.where(wrap, .009, 9.), rounds=8, soft=60, press=lambda P: ramp(top - .075, top - .045, P[:, 1]), thin=lambda P: (np.abs(P[:, 0]) < .035) & (P[:, 1] < -.03) & (P[:, 2] > -.03) & (P[:, 2] < .10))
def leathers(mesh, skin):
    p, n, uv, t = mesh; p = p * .01; j = J[skin.sex]; cro = {'f': -.055, 'm': -.085}[skin.sex]; hip = .80 + (j['hip'][1] - cro) / 1.13; a, b, e = (.095, hip, .0), (.109, hip - .407, .016), (.116, .100, .040); upper, lower = Limb(a, b, j['hip'], j['knee'], 1.06), Limb(b, e, j['knee'], j['ankle'], 1.06)
    leg = mirrored(p, lambda q: bend(q, upper, lower)); up = p[:, 1] - hip; trunk = np.c_[p[:, 0] * 1.10, j['hip'][1] + up * np.where(up > 0, .80, 1.13), p[:, 2] * 1.10 + .048]; on = ramp(hip - .06, hip - .20, p[:, 1])[:, None]; c = Cloth(trunk * (1 - on) + leg * on, n, uv, t); c.src = p
    return c, np.where(p[:, 1] > .80, 'trunk', np.where(p[:, 0] > 0, 'leg+', 'leg-')), dict(low=.0032, high=np.where(p[:, 1] < .48, .0045, np.where(p[:, 1] > .85, .006, .010)), rounds=8, soft=8, thin=lambda P: (np.abs(P[:, 0]) < .02) & (P[:, 1] < .0) & (P[:, 1] > -.14))
def laced(mesh, skin):
    p, n, uv, t = mesh; j = J[skin.sex]; k = 1.075; foot = p[:, 1] < .05; mid = np.array([p[foot, 0].mean(), 0, 0]); f = p[foot] - p[foot].mean(0); ax = np.linalg.svd(f[:, [0, 2]], full_matrices=False)[2][0]; ax = ax * -np.sign(ax[1]); yaw = turn(np.array([ax[0], 0, ax[1]]), np.array([.18, 0, -1.])); box = (p[foot] - p[foot].mean(0)) @ yaw.T; g = (p - [p[foot, 0].mean(), 0, p[foot, 2].mean()]) @ yaw.T * k
    heel = (box[:, 2].max() * k); g += [.221, -.909 - skin.sole + .0005, .098 - heel + .006]; shaft = g.copy(); up = (g[:, 1] + .800).clip(0, 1); m = (p[:, 1] > .18) & (p[:, 1] < .22); at = g[m].mean(0); q = .5 * (np.array(j['ankle']) + j['knee']); lean = (np.array(j['knee']) - j['ankle']); lean = lean / lean[1]; want = np.array(j['ankle']) + lean * (at[1] - j['ankle'][1])
    shaft[:, [0, 2]] += (want - at)[[0, 2]] * ramp(-.84, -.72, g[:, 1])[:, None] + lean[[0, 2]] * np.maximum(g[:, 1] - at[1], 0)[:, None] * 1.0; both = np.concatenate([shaft, shaft * [-1, 1, 1]]); N = len(p); c = Cloth(both, np.concatenate([n, n * [-1, 1, 1]]), np.concatenate([uv, uv]), np.concatenate([t, t[:, ::-1] + N])); return c, np.where(both[:, 0] > 0, 'leg+', 'leg-'), dict(low=np.where(both[:, 1] > -.80, .0095, .003), rounds=6, soft=10, keep=.02)

def around(skin, y, tilt, mid, turns):
    """How far the skin is from an axis through the neck, along a plane that falls towards the front."""
    b = skin.body; P = b.p; m = (np.abs(P[:, 1] - (y + tilt * (P[:, 2] - mid))) < .006) & (np.abs(P[:, 0]) < .13) & (b.kind_p if hasattr(b, 'kind_p') else True); q = P[m]; h = ConvexHull(q[:, [0, 2]]).equations
    ray = np.c_[np.sin(turns), -np.cos(turns)]; s = ray @ h[:, :2].T; off = h[:, 2] + h[:, :2] @ [0, mid]; return np.where(s > 1e-6, -off / np.where(s > 1e-6, s, 1), 9).min(1)
def clear_of(skin, q, t, least, mid=None, rounds=14, wide=.012):
    """Widens what goes around a neck or a finger until nothing of it is in the skin, without a dent in it."""
    tree = cKDTree(q); close = tree.query(q, min(96, len(q))); k = np.exp(-(close[0] / wide) ** 2); k /= k.sum(1, keepdims=True)
    for _ in range(rounds):
        d, n, _ = skin.below(q, np.full(len(q), 'all')); push = np.maximum(least - d, 0)
        if push.max() < 1e-5: break
        out = np.maximum.reduce([push[close[1][:, :32]].max(1) * .5, push]); n = (n[close[1]] * k[..., None]).sum(1); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]; q = q + n * ((out[close[1]] * k).sum(1))[:, None]
    d, _, _ = skin.below(q, np.full(len(q), 'all')); print('least above the skin', (d.min() * 1000).round(2), 'mm'); return q
def collar(mesh, skin):
    p, n, uv, t = mesh; p = p * [-1, 1, -1]; n = n * [-1, 1, -1]   # It lies flat, with the ring of the front at +y.
    band = np.abs(p[:, 2]) > 4.9; q = p[band]; r0 = 29.; A = np.c_[2 * q[:, 0], 2 * q[:, 1], np.ones(len(q))]; s = np.linalg.lstsq(A, (q[:, :2] ** 2).sum(1), rcond=None)[0]; cx, cy = s[:2]; r0 = np.sqrt(s[2] + cx * cx + cy * cy); d = p[:, :2] - [cx, cy]; r = np.hypot(*d.T); a = np.arctan2(d[:, 0], d[:, 1])
    y, mid = {'f': (.607, .050), 'm': (.604, .054)}[skin.sex]; tilt = .22; turns = np.linspace(-np.pi, np.pi, 721); R = np.maximum(around(skin, y - .008, tilt, mid, turns), around(skin, y + .008, tilt, mid, turns)); R = np.minimum(R, np.median(R) * 1.5); R = gaussian_filter1d(R, 16, mode='wrap') + .0025; k = 2 * np.pi * R.mean() / (2 * np.pi * r0); print('collar', round(r0, 2), 'scale', round(k, 5), 'neck', R.min().round(3), R.max().round(3))
    k = min(k, .0021); rr = np.interp(a, turns, R) + (r - r0) * k; h = p[:, 2] * k * 1.05; q = np.c_[np.sin(a) * rr, h, mid - np.cos(a) * rr]; q[:, 1] += y + tilt * (q[:, 2] - mid); q = clear_of(skin, q, t, .0012); return solidly(q, n, uv, t, {4: .75, 5: .25})
def crosses(mesh, skin):
    p, n, uv, t = mesh; y, back = {'f': (.583, .020), 'm': (.590, .018)}[skin.sex]; k = {'f': 1.0, 'm': 1.16}[skin.sex]; q = p * k; q = q + [0, y - q[:, 1].max(), {'f': .1235, 'm': .124}[skin.sex] - q[:, 2].max()]; c = Cloth(q, n, uv, t); c.src = p; return c, np.full(len(p), 'trunk'), dict(low=.0030, rounds=8, soft=10, keep=.02)
def solidly(q, n, uv, t, bones):
    c = Cloth(q, n, uv, t); w = np.zeros((len(q), 32))
    for b, s in bones.items(): w[:, b] = s
    return c, w, None
def ringed(mesh, skin, side, finger, mid, r0, up):
    """On a finger: its middle and its direction come from the hand. The face looks away from the body."""
    b = skin.body; P = b.p; w0 = np.array(J[skin.sex]['wrist']); ax = np.array({'f': (.101, -.994, .033), 'm': (.031, -.999, .035)}[skin.sex]); ax = ax / np.linalg.norm(ax); lo, hi, reach = finger; d = (P - w0) @ ax; z = (P - w0) @ np.array([.072, .040, .997]); on = (P[:, 0] > 0) & (b.w[:, 13] > .8) & (z > lo) & (z < hi); a, e = [P[on & (np.abs(d - r) < .005)].mean(0) for r in (reach - .008, reach + .012)]; ax = (e - a) / np.linalg.norm(e - a); at = a + ax * .008
    ring = P[on & (np.abs((P - at) @ ax) < .004)] - at; ring -= np.outer(ring @ ax, ax); size = np.linalg.norm(ring, axis=1); r = np.percentile(size, 88) + .0004; k = r / r0; out = np.array([1., 0, 0]); out -= ax * (out @ ax); out /= np.linalg.norm(out); y = -ax * up; x = np.cross(y, out); B = np.stack([x, y, out]); print('finger', at.round(3), 'radius', r.round(4))
    p, n, uv, t = mesh; q = (p * [-1, 1, -1] - mid) * k @ B + at; n = n * [-1, 1, -1] @ B
    if side < 0: q, n, t = q * [-1, 1, 1], n * [-1, 1, 1], t[:, ::-1]
    q = clear_of(skin, q, t, .0002, wide=.004); return solidly(q, n, uv, t, {13 if side > 0 else 9: 1.})
def skull(mesh, skin): return ringed(mesh, skin, 1, (-.056, -.029, .124), np.array([0, .05, -1.12]), 1.24, 1)
def celtic(mesh, skin): return ringed(mesh, skin, -1, (-.032, -.005, .124), np.array([-1.0605, .015, 1.095]), .172, 1)

# The silver over the eyes. Flat it is 0.58 m long: x goes around the head, y up from the eyes, z away from the skin.
SX, SY = (-.2922, .2922), (-.062, .088); DOT = .000285
def bands(x):
    a = np.abs(x); S = lambda a_, b_, v: ramp(a_, b_, v); B = lambda v, w: np.exp(-(v / w) ** 2); up = .030 * S(.095, .145, a)
    return up + .0225 - .0165 * S(.060, .120, a) + .0075 * B(a, .011) + .0030 * B(a - .045, .012), up - .0205 + .0145 * S(.055, .120, a) + .0125 * B(a, .0125) - .0060 * B(a - .040, .014)
def paint_veil():
    x = np.arange(SX[0], SX[1], DOT); y = np.arange(SY[0], SY[1], DOT)[::-1]; X, Y = np.meshgrid(x, y); top, low = bands(X); edge = np.maximum(Y - top, low - Y) * .82; a = np.abs(X); box = lambda x, y, p, q: np.hypot(np.maximum(np.abs(x) - p, 0), np.maximum(np.abs(y) - q, 0)) + np.minimum(np.maximum(np.abs(x) - p, np.abs(y) - q), 0)
    cross = lambda x, y, s: np.minimum(box(x, y, .0012 * s + .055 * np.abs(y), .0118 * s), box(x, y - .0025 * s, .0066 * s, .0012 * s + .055 * np.abs(x))); hole = np.minimum(cross(a - .0345, Y + .0005, 1.), np.minimum(cross(a - .0690, Y - .0020, .5), cross(a, Y - .0125, .55)))
    dice = np.random.default_rng(7); cloud = lambda s: (lambda g: (g - g.mean()) / g.std())(gaussian_filter(dice.normal(size=X.shape), s / DOT)); big, mid, fine = cloud(.006), cloud(.0016), cloud(.0004); B = lambda v, w: np.exp(-(v / w) ** 2)
    # Soot sits in the grooves, beside the raised lines, and around the rivets. What is touched is bright.
    dirt = .85 * B(-edge - .0038, .0010) + .75 * B(hole - .0026, .0009) + .45 * B(-edge - .0023, .0005) + (.20 + .16 * big + .10 * mid).clip(0, 1) * (edge < 0); 
    for v in (.084, .094, .104): t, l = bands(np.full(1, v)); dirt += .7 * B(np.hypot(a - v, Y - (t + l) / 2) - .0024, .0006)
    dirt = (dirt + .25 * B(Y - top - .002, .004) * (Y > top - .001)).clip(0, 1); bright = .80 * (1 - dirt) ** 1.3 + .13; C = np.stack([bright, bright * .985, bright * mix(.955, .90, dirt), np.ones_like(bright)], -1)
    # Fine scratches, and a hammered face.
    h = .00005 * mid + .000012 * fine; gx, gy = np.gradient(h, DOT, axis=1), -np.gradient(h, DOT, axis=0); K = np.stack([.502 - gx * .45, .502 - gy * .45, (.27 + .30 * dirt + .03 * mid).clip(.15, .7), np.ones_like(bright)], -1); store('veil', C, K)
def torus(R, r, m=14, n=6):
    u, v = np.meshgrid(np.arange(m) * 2 * np.pi / m, np.arange(n) * 2 * np.pi / n, indexing='ij'); p = np.stack([(R + r * np.cos(v)) * np.cos(u) * 1.35, (R + r * np.cos(v)) * np.sin(u), r * np.sin(v)], -1).reshape(-1, 3); i = np.arange(m * n).reshape(m, n); a, b, c, d = i, np.roll(i, -1, 0), np.roll(np.roll(i, -1, 0), -1, 1), np.roll(i, -1, 1); return p, np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
def drop(s):
    """A small cross to hang from a chain."""
    P, T = [], []; 
    for (x, y, a, b) in ((0, -.0062, .0009, .0060), (0, -.0042, .0036, .0009)):
        for k, (cx, cy, hx, hy, hz) in enumerate([(x, y, a, b, .0007)]):
            q = np.array([[i, j, l] for i in (-1, 1) for j in (-1, 1) for l in (-1, 1)], float); f = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]]); v = q[f.ravel()] * [hx, hy, hz] + [cx, cy, 0]; T.append(np.arange(36).reshape(-1, 3) + sum(map(len, P))); P.append(v)
    return np.concatenate(P) * s, np.concatenate(T)
def chains():
    """Chains that hang over the cheeks, in loops, below the silver."""
    P, T, o = [], [], 0
    def put(p, t): nonlocal o; P.append(p); T.append(t + o); o += len(p)
    for side in (-1, 1):
        for x0, x1, sag in ((.028, .060, .010), (.028, .088, .026), (.060, .104, .013)):
            s = np.linspace(0, 1, 400); x = mix(x0, x1, s); y = mix(bands(np.array([x0]))[1][0], bands(np.array([x1]))[1][0], s) + .0015 - sag * 4 * s * (1 - s); far = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]; n = int(far[-1] / .0027); 
            for i, d in enumerate((np.arange(n) + .5) * far[-1] / n):
                j = np.searchsorted(far, d).clip(1, 399); g = np.array([x[j] - x[j - 1], y[j] - y[j - 1], 0]); g /= np.linalg.norm(g); side_ = np.array([-g[1], g[0], 0]); out = np.array([0, 0, 1.]); u, v = (side_, out) if i % 2 else (out, -side_); p, t = torus(.00125, .00036); q = p @ np.stack([g, u, v]) + [x[j], y[j], .0016]; put(q * [side, 1, 1], t if side > 0 else t[:, ::-1])
            if sag > .02: i = y.argmin(); p, t = drop(1.25); put((p + [x[i], y[i] - .0005, .0016]) * [side, 1, 1], t if side > 0 else t[:, ::-1])
    return np.concatenate(P), np.concatenate(T)
def veil(mesh, skin):
    P, F = [], []
    for l in open(f'{MODELS}/veil.obj'):
        if l[0] == 'v': P.append([float(x) for x in l.split()[1:]])
        elif l[0] == 'f': F.append([int(x) - 1 for x in l.split()[1:]])
    P, F = np.array(P), np.array(F); _, first, same = np.unique(np.round(P * 1e5).astype(np.int64), axis=0, return_index=True, return_inverse=True); P = P[first]; F = same.ravel()[F]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
    Q, T = chains(); link = np.r_[np.zeros(len(P), bool), np.ones(len(Q), bool)]; p = np.concatenate([P, Q]); t = np.concatenate([F, T + len(P)]); b = skin.body; eye = .732; H = b.p[b.p[:, 1] > .64]; turns = np.linspace(-np.pi, np.pi, 721); ray = np.c_[np.sin(turns), -np.cos(turns)]; rows = np.arange(.66, .80, .006)
    def reach(lo, hi, hull):
        m = (H[:, 1] > lo) & (H[:, 1] < hi); q = H[m][:, [0, 2]] - [0, .02]
        if hull: e = ConvexHull(q).equations; s = ray @ e[:, :2].T; return np.where(s > 1e-6, -e[:, 2] / np.where(s > 1e-6, s, 1), 9).min(1)
        a = np.arctan2(q[:, 0], -q[:, 1]); r = np.hypot(*q.T); return np.array([r[np.abs((a - u + np.pi) % (2 * np.pi) - np.pi) < .05].max(initial=.07) for u in turns])
    R = np.stack([gaussian_filter1d(reach(y - .005, y + .005, True if y > .722 else False), 9, mode='wrap') for y in rows]); mid = (rows > .712) & (rows < .766); line = np.stack([np.ones(mid.sum()), rows[mid] - eye], 1); fitted = np.linalg.lstsq(line, R[mid], rcond=None)[0]; plane = np.stack([np.ones(len(rows)), (rows - eye).clip(-.022, .036)], 1) @ fitted; plane += (R[mid] - line @ fitted).max(0).clip(0) ; plane = gaussian_filter1d(plane, 12, axis=1, mode='wrap')
    arc = np.r_[0, np.cumsum(np.hypot(*np.diff(ray * (plane[len(rows) // 2] + .005)[:, None], axis=0).T))]; arc -= arc[360]; scale = arc[-1] / SX[1]; print('around the head', arc[-1].round(4) * 2)
    far = np.where(np.abs(p[:, 0]) > .11, .11 + (np.abs(p[:, 0]) - .11) * ((arc[-1] - .11) / (SX[1] - .11)), np.abs(p[:, 0])) * np.sign(p[:, 0]); a = np.interp(far, arc, turns); y = eye + p[:, 1]
    from scipy.ndimage import map_coordinates
    look = lambda R: map_coordinates(R, [((y - rows[0]) / .006).clip(0, len(rows) - 1), (a + np.pi) / (2 * np.pi) * 720], order=1); r = look(plane); skin_r = look(R); hang = ramp(-.018, -.032, p[:, 1]) * link; r = np.where(link, np.maximum(mix(r, skin_r, hang), skin_r), r) + .0042 + p[:, 2] + .16 * np.maximum(p[:, 1] - .032, 0) * (np.abs(p[:, 0]) < .1)
    q = np.c_[np.sin(a) * r, y, .02 - np.cos(a) * r]; uv = np.c_[(p[:, 0] - SX[0]) / (SX[1] - SX[0]), (SY[1] - p[:, 1]) / (SY[1] - SY[0])]; return solidly(q, U.normals(q, t), uv, t, {5: 1.})

PAINT = {'rock': paint_rock, 'gambeson': lambda: paint('gambeson', soot, leave=('BaseMesh', 'Mannequin')), 'corset': lambda: paint('corset', night), 'plaid': lambda: paint('plaid', solid), 'leathers': lambda: paint('leathers', black), 'laced': lambda: paint('laced', old),
         'collar': lambda: paint('collar', steel), 'crosses': lambda: paint('crosses', silver, leave=('Pawn',)), 'skull': lambda: paint('skull', silver), 'celtic': lambda: paint('celtic', silver, (512, 512)), 'veil': paint_veil}
def covered(c, skin, sleeves, margin=.030):
    """Skin with cloth in front of it that is further than `margin` from any that has none: from every opening, that is."""
    a, b, d = [c.p[c.t[:, i]] for i in range(3)]; area = np.linalg.norm(np.cross(b - a, d - a), axis=1) / 2; dice = np.random.default_rng(2); i = np.repeat(np.arange(len(a)), np.ceil(area / 1.1e-5).astype(int)); r = dice.random((len(i), 2)); far = r.sum(1) > 1; r[far] = 1 - r[far]; cloth = cKDTree(a[i] + (b - a)[i] * r[:, :1] + (d - a)[i] * r[:, 1:])
    B = skin.body; p = B.all_at; real = np.flatnonzero(np.linalg.norm(skin.n, axis=1) > .5); n = skin.n[real[cKDTree(B.p[real]).query(p)[1]]]; side = np.cross(n, [.3, .2, .93]); side /= np.maximum(np.linalg.norm(side, axis=1), 1e-9)[:, None]; up = np.cross(n, side); ok = (B.kind == 0) & (np.linalg.norm(n, axis=1) > .5); seen = np.zeros(len(p))
    for k in range(7):
        u = 2 * np.pi * k / 6; tilt = .35 * (k < 6); way = n * np.cos(tilt) + (side * np.cos(u) + up * np.sin(u)) * np.sin(tilt); hit = np.zeros(len(p), bool)
        for far in np.linspace(-.004, .066, 22): q = ok & ~hit; hit[q] = cloth.query(p[q] + way[q] * far, distance_upper_bound=.0055)[0] < 1
        seen += hit / 7
    near = np.flatnonzero(ok); seen = seen[near[cKDTree(p[near]).query(p, 24)[1]]].mean(1); bare = ok & (seen < .5); on = ok & ~bare & (cKDTree(p[bare]).query(p)[0] > margin); x, y, arm = np.abs(p[:, 0]), p[:, 1], B.all_arm
    # Below the arms two walls of cloth meet, which no look from the skin gets past.
    return on | (ok & sleeves & ((arm > .3) & (y > .125) & (y < .50) | (x > .11) & (y > .28) & (y < .47)))
def dress(job):
    sex, made = job; skin = Skin(sex); skin.sole = skin.body.head['sole']; new, hides = [], {}
    for n in made:
        c, w, how = globals()[n](made[n], skin)
        if how is not None: w = fit(c, skin, w, **how)
        if n in ('rock', 'gambeson'): hang_straight(c, 1 - ramp(.15, .45, c.calm(w[:, [7, 8, 9, 11, 12, 13]].sum(1)[np.unique(c.place, return_index=True)[1]][:, None], 4)[c.place, 0]))
        d, _, _ = skin.below(c.p, np.full(len(c.p), 'all')); print(f'{n}_{sex}: {len(c.p)} points, {len(c.t)} triangles, y {c.p[:, 1].min():.3f} to {c.p[:, 1].max():.3f}, x to {np.abs(c.p[:, 0]).max():.3f}, in the skin {100 * (d < 0).mean():.2f} %, median above it {1000 * np.median(d):.1f} mm', flush=True); new.append(write(n, sex, c, w, *MADE[n], n))
        if MADE[n][0] == 'top': hides[MADE[n][1]] = covered(c, skin, n != 'corset'); print(f'{n}_{sex} closes in {hides[MADE[n][1]].sum()} points', flush=True)
    head, blob = U.read('body_' + sex); head['garments'] = [g for g in head['garments'] if g['name'] not in made] + new; v = head['hidden']; hidden = U.ints(blob, v)[:, 0]
    for bit, on in hides.items(): hidden = (hidden & ~(1 << bit)) | (on.astype(np.int64) << bit)
    blob[v[0]:v[0] + v[1] * 4] = U.coded(hidden.astype('u4')[:, None]); U.write('body_' + sex, head, blob)
LONGEST = {'rock': .050, 'gambeson': 1.3, 'plaid': 1.1, 'leathers': 1.3}   # In the units of each model, a little over a centimetre.
def painted(n): mesh = PAINT[n](); return n, finer(mesh, LONGEST[n]) if n in LONGEST else mesh
def main():
    from multiprocessing import Pool
    with Pool(4) as p: made = dict(p.map(painted, sys.argv[3:] or list(MADE), 1))
    with Pool(2) as p: p.map(dress, [(sex, made) for sex in 'fm'])
if __name__ == '__main__': main()
