"""Packs the characters for the web pages into play/web/pack: python3 pack.py [rig] [body] [clothes] [hair]

Reads the bodies (f.bin), clothes (clothes_f.bin), and skeletons (rig_f.bin) of play/web, and writes small files that load on
their own: the body, each garment, and guide hairs for each hairstyle, which look.js grows into strands.
Run it after styles.py, motion.py, or bake_clothes.cjs. Needs numpy and scipy.

A file is gzip over: length of the JSON head (u32), the head, padding to 4 bytes, and the arrays. The head
lists arrays as [offset, count, type, columns]. Integers are stored per column as differences, bytes split,
because that compresses about twice as well.
"""
import gzip, json, struct, sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, str(Path(__file__).parent))
import hair
HERE = Path(__file__).parent; WEB = HERE.parents[2] / 'play/web'; OUT = WEB / 'pack'
K = 20                                                 # Points along a guide hair.

class Pack:
    def __init__(self, **head): self.head, self.blob = head, bytearray()
    def add(self, a):
        """An integer array of shape (n, columns)."""
        a = np.asarray(a); a = a.reshape(len(a), -1); size = a.dtype.itemsize; u = a.astype(a.dtype).view(f'u{size}').reshape(a.shape)
        d = np.diff(u.astype(np.int64), axis=0, prepend=0) & (2 ** (8 * size) - 1); half = 2 ** (8 * size - 1)
        s = np.where(d >= half, d - 2 * half, d); z = ((s << 1) ^ (s >> 63)).astype(f'<u{size}')
        at = len(self.blob); self.blob += np.ascontiguousarray(z.T).view('u1').reshape(-1, size).T.tobytes()
        return [at, len(a), a.dtype.str[1:], a.shape[1]]
    def floats(self, a):
        """Floats as 16-bit steps between the least and the most of each column."""
        a = np.asarray(a, float); a = a.reshape(len(a), -1); lo = a.min(0); span = np.maximum(a.max(0) - lo, 1e-9)
        return dict(q=self.add(np.round((a - lo) / span * 65535).astype('u2')), lo=lo.round(7).tolist(), span=span.round(7).tolist())
    def write(self, name):
        text = json.dumps(self.head, separators=(',', ':')).encode(); text += b' ' * (-len(text) % 4); path = OUT / (name + '.bin.gz')
        path.write_bytes(gzip.compress(struct.pack('<I', len(text)) + text + bytes(self.blob), 9, mtime=0)); print(f'{path.name:24} {path.stat().st_size // 1024:5} KB')

def read_body(sex):
    raw = (WEB / f'{sex}.bin').read_bytes(); n, k = struct.unpack('<II', raw[:8]); a = np.frombuffer(raw, '<f4', n * 7, 8).reshape(n, 7)
    return a[:, :3].astype(float), a[:, 3:6].astype(float), np.frombuffer(raw, 'u1', n * 28, 8).reshape(n, 28)[:, 24:], np.frombuffer(raw, '<u4', k, 8 + n * 28).reshape(-1, 3)

def read_clothes(sex):
    raw = (WEB / f'clothes_{sex}.bin').read_bytes(); n = struct.unpack('<I', raw[:4])[0]
    return json.loads(raw[4:4 + n]), lambda r, t: np.frombuffer(raw, t, r[1], 4 + n + r[0])

to_study = lambda p: np.stack([-p[..., 0], p[..., 2], p[..., 1] + .9], -1)   # The Blender scenes: +Z up, face towards -Y.
to_game = lambda p: np.stack([-p[..., 0], p[..., 2] - .9, p[..., 1]], -1)

def read_rig(sex):
    raw = (WEB / f'rig_{sex}.bin').read_bytes(); n = struct.unpack('<I', raw[:4])[0]
    return json.loads(raw[4:4 + n]), lambda r, t: np.frombuffer(raw, t, r[1], 4 + n + r[0])

def rig(sex):
    head, get = read_rig(sex); k = Pack(joints=get(head['joints'], '<f4').astype(float).round(6).tolist(), soles=get(head['soles'], '<f4').astype(float).round(6).tolist(), clips=[], skins={})
    for c in head['clips']: k.head['clips'].append(dict(name=c['name'], time=c['time'], speed=c['speed'], rot=k.add(get(c['rot'], '<i2').reshape(-1, 88)), hips=k.floats(get(c['hips'], '<f4').reshape(-1, 3)), down=k.add(get(c['down'], 'u1').reshape(-1, 4))))
    for name in head['skins']:
        if name in ('shape', 'worn_tights', 'worn_skirt', 'worn_tank'): k.head['skins'][name] = k.add(get(head['skins'][name], 'u1').reshape(-1, 8))
    k.write(f'rig_{sex}')

def beneath(p, n, verts, tris, away=.10, margin=.035, same=False):
    """Which points lie under a garment, `margin` or more from its edges. `same`: the points are the garment's own inner layers."""
    a, b, c = (verts[tris[:, i]] for i in range(3)); m = np.cross(b - a, c - a); m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-12)
    w = np.array([[i, j, 6 - i - j] for i in range(7) for j in range(7 - i)]) / 6; spots = np.einsum('kw,wnc->knc', w, np.stack([a, b, c])).reshape(-1, 3); turned = np.tile(m, (len(w), 1))
    # Comparing directions too finds the outside of a jacket, not its lining.
    tree = cKDTree(np.c_[spots, turned * .006]); covered = np.zeros(len(p), bool)
    for d in np.arange(.003 if same else 0, away, .004):                                        # Walk outwards until the garment is met.
        i = np.flatnonzero(~covered); dist, j = tree.query(np.c_[p[i] + n[i] * d, n[i] * .006], distance_upper_bound=.0055); hit = np.isfinite(dist); j = np.minimum(j, len(spots) - 1)
        off = spots[j] - p[i]; hit &= (turned[j] * n[i]).sum(1) > .3
        if same: hit &= (off * n[i]).sum(1) > .002
        covered[i[hit]] = True
    if not same:                                                                               # Bare spots that do not reach the neck, a hand or the waist are folds of an armpit.
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        i = np.flatnonzero(~covered); e = cKDTree(p[i]).query_pairs(.012, output_type='ndarray'); _, part = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(i),) * 2), directed=False)
        size = np.bincount(part); far = np.zeros(len(size)); np.maximum.at(far, part, cKDTree(p[covered]).query(p[i])[0]); covered[i[(size[part] < 260) & (far[part] < .04)]] = True
    bare = p[~covered]; return covered & (cKDTree(bare).query(p)[0] > margin if len(bare) else True)

def body(sex):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    p, n, c, t = read_body(sex); head, get = read_clothes(sex); count = head['count']; vit, rig = np.load(HERE / 'vit.npz'), np.load(HERE / 'rig.npz'); F, mi = vit['F'], vit['mi']
    _, part = connected_components(coo_matrix((np.ones(len(t) * 2), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), (len(p),) * 2), directed=False)
    size = np.bincount(part)[part]; stays = (np.arange(len(p)) < count) | (size > 40)          # What is left out is hair, brows, and lashes.
    place = np.cumsum(stays) - 1; tris = place[t[stays[t].all(1)]]; ids = np.flatnonzero(stays)
    kind = np.zeros(len(p), 'u1'); kind[np.unique(F[mi == 1])] = 3; kind[count:] = 4           # 0 skin, 2 eyes, 3 inside of the mouth, 4 cloth
    for m in (0, 2, 3): kind[np.unique(F[mi == m])] = 2
    skin = np.flatnonzero(kind[:count] == 0); roots = to_game(hair.guides(to_study(p[:count]), sex == 'f', n=6000)[:, 0])
    near = np.array([len(x) for x in cKDTree(roots).query_ball_point(p[skin], .009)]); scalp = np.zeros(len(p)); scalp[skin] = np.clip(near / 14, 0, 1)
    brows = strands_of(p, t, part, size)[0][:, 0]; brow = np.zeros(len(p)); brow[skin] = np.clip(np.array([len(x) for x in cKDTree(brows).query_ball_point(p[skin], .004)]) / 6, 0, 1)
    # The scalp was painted dark, to hide under the old hair. The shader does that now.
    c = c.copy(); top = p[skin, 1] > .70; close = np.zeros(len(skin), bool); close[top] = cKDTree(roots).query(p[skin[top]])[0] < .024; light = c[skin, 0].astype(float); dark = skin[close & (light < .97 * np.median(light[top & ~close]))]; fine = np.setdiff1d(skin[top], skin[close]); d, i = cKDTree(p[fine]).query(p[dark], k=12); c[dark, :3] = c[fine[i], :3].mean(1)
    arms = np.zeros(len(p)); arms[:count] = get(head['arms'], 'u1') / 255; lip = np.zeros(len(p)); lip[:count] = rig['lip']; ao = np.zeros(len(p)); ao[:count] = rig['ao']
    k = Pack(count=count, sole=head['sole'], eyes=[])
    for s in (-1, 1):
        ball = np.unique(F[mi == 3]); ball = ball[p[ball, 0] * s > 0]; iris = np.unique(F[np.isin(mi, (0, 2))]); iris = iris[p[iris, 0] * s > 0]
        q = p[ball]; x = np.linalg.lstsq(np.c_[2 * q, np.ones(len(q))], (q ** 2).sum(1), rcond=None)[0]; mid = p[iris].mean(0); look = mid - x[:3]; look /= np.linalg.norm(look)
        off = p[iris] - mid; k.head['eyes'].append(dict(at=mid.round(5).tolist(), look=look.round(4).tolist(), iris=round(float(np.linalg.norm(off - (off @ look)[:, None] * look, axis=1).max()), 5), r=round(float(np.sqrt(x[3] + x[:3] @ x[:3])), 5)))
    k.head['at'] = k.floats(np.c_[p, arms][ids]); k.head['normal'] = k.add(np.round(np.clip(n[ids], -1, 1) * 127).astype('i1'))
    k.head['color'] = k.add(np.c_[c[ids, :3], kind[ids]].astype('u1')); k.head['marks'] = k.add(np.round(np.c_[lip, ao, scalp, brow][ids] * 255).astype('u1'))
    hidden = np.array(get(head['hidden'], '<u4')); q = np.flatnonzero(kind[:count] == 0)
    for g in head['garments']:
        if g['slot'] == 'top' and 'bit' in g:
            v = get(g['verts'], '<f4').reshape(-1, 6)[:, :3].astype(float); on = beneath(p[q].astype(float), n[q].astype(float), v, get(g['tris'], '<u2').reshape(-1, 3).astype(int)) & (p[q, 1] > v[:, 1].min() + .08)
            old = (hidden[q] >> g['bit'] & 1).sum(); hidden[q[on]] |= np.uint32(1 << g['bit']); print(sex, g['name'], 'hides', old, '->', (hidden[q] >> g['bit'] & 1).sum())
    k.head['tris'] = k.add(tris.reshape(-1, 3).astype('u2')); k.head['hidden'] = k.add(hidden[ids])
    k.head["skin"] = k.floats(get(head['skin']['verts'], '<f4').reshape(-1, 4)); k.head['skinTris'] = k.add(get(head['skin']['tris'], '<u4').reshape(-1, 3))
    k.head['garments'] = [{a: g[a] for a in g if a not in ('verts', 'drape', 'tris')} for g in head['garments']]
    joints, bones = read_rig(sex); held = np.zeros((len(p), 8), 'u1'); held[:, 0] = 5; held[:, 4] = 255; b = bones(joints['skins']['body'], 'u1').reshape(-1, 8); held[:len(b)] = b; k.head['bones'] = k.add(held[ids])
    print(sex, 'eyes', k.head['eyes'][0], 'verts', len(ids)); k.write(f'body_{sex}')

def soft_bones(v, t, bones, rounds=10):
    """Bone weights that change gradually over a garment, and are the same on both sides of a seam: else the seams open."""
    from scipy.sparse import coo_matrix, diags
    one = np.unique(np.round(v, 5), axis=0, return_inverse=True)[1].ravel(); n = one.max() + 1; at = np.zeros((n, 3)); at[one] = v; W = np.zeros((n, 22)); count = np.bincount(one)
    for i in range(4): np.add.at(W, (one, bones[:, i]), bones[:, 4 + i] / 255.)
    W /= count[:, None]; e = one[np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])]; near = cKDTree(at).query_pairs(.006, output_type='ndarray'); e = np.concatenate([e, near])
    A = coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr(); A.data[:] = 1; A = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    for _ in range(rounds): W = .5 * W + .5 * (A @ W)
    top = np.argsort(-W, axis=1)[:, :4]; w = np.take_along_axis(W, top, 1); w /= w.sum(1, keepdims=True); q = np.round(w * 255).astype(int); q[:, 0] += 255 - q.sum(1)
    return np.concatenate([top, q], 1).astype('u1')[one]

def clothes(sex):
    head, get = read_clothes(sex); joints, bones = read_rig(sex)
    for g in head['garments']:
        if g['slot'] == 'hair': continue
        k = Pack(name=g['name']); k.head['verts'] = k.floats(get(g['verts'], '<f4').reshape(-1, 6)); k.head['drape'] = k.floats(get(g['drape'], '<f4').reshape(-1, 3)); k.head['tris'] = k.add(get(g['tris'], '<u2').reshape(-1, 3)); b = bones(joints['skins'][g['name']], 'u1').reshape(-1, 8)
        if g['slot'] in ('top', 'bottom') and g['name'] != 'tank': b = soft_bones(get(g['verts'], '<f4').reshape(-1, 6)[:, :3].astype(float), get(g['tris'], '<u2').reshape(-1, 3).astype(int), b)
        k.head['bones'] = k.add(b)
        if g['name'] in ('jacket', 'suit'):
            # The shirt under it is simulated, but only its visible part is drawn.
            v = get(g['verts'], '<f4').reshape(-1, 6)[:, :3].astype(float); t = get(g['tris'], '<u2').reshape(-1, 3).astype(int); one = np.unique(np.round(v, 4), axis=0, return_inverse=True)[1].ravel(); m = np.zeros((one.max() + 1, 3)); face = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
            for i in range(3): np.add.at(m, one[t[:, i]], face)
            under = beneath(v, unit(m)[one], v, t, .06, .02, same=True); seen = t[~under[t].all(1)]; k.head['seen'] = k.add(seen.astype('u2')); print(sex, g['name'], 'draws', len(seen), 'of', len(t))
        k.write(f"{g['name']}_{sex}")

# --- Hair ----------------------------------------------------------------------------------------
def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)

def even(P, k=K, dense=1):
    """The same curves with points at equal distances, or closer near the root."""
    if not len(P): return np.zeros((0, k, 3))
    s = np.r_['1', np.zeros((len(P), 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1)]; u = np.linspace(0, 1, k) ** dense
    return np.stack([np.stack([np.interp(u * s[i, -1], s[i], P[i, :, j]) for j in range(3)], 1) for i in range(len(P))])

def strands_of(p, t, part, size):
    """Center lines of the brow and lash hairs that the Blender scene made: 6 or 8 points each."""
    out = {}
    for n in (12, 16):
        ids = np.flatnonzero(size == n); groups = ids[np.argsort(part[ids], kind='stable')].reshape(-1, n); out[n] = p[groups].reshape(-1, n // 2, 2, 3).mean(2)
    a, b = out[12], out[16]; every = [a, b]; flat = [(q[:, 0, 1] > .744) for q in every]
    return np.concatenate([even(q[f], 8) for q, f in zip(every, flat)]), np.concatenate([even(q[~f], 8) for q, f in zip(every, flat)])

class Surface:
    def __init__(self, p, n): self.p, self.n, self.tree = p, n, cKDTree(p)
    def push(self, q, clear):
        """Moves points out to at least `clear` from the skin."""
        d, i = self.tree.query(q, k=4); w = 1 / (d + .002) ** 2; w /= w.sum(1, keepdims=True); at = (self.p[i] * w[..., None]).sum(1); n = unit((self.n[i] * w[..., None]).sum(1))
        h = ((q - at) * n).sum(1); near = d[:, 0] < .09; return q + n * (np.where(near, np.maximum(clear - h, 0), 0))[:, None], n

def styles(sex):
    p, n, c, t = read_body(sex); count = read_clothes(sex)[0]['count']; v = to_study(p[:count]); normal = n[:count][:, [0, 2, 1]] * [-1, 1, 1]
    kind = np.isin(np.arange(count), np.unique(np.load(HERE / 'vit.npz')['F'][np.isin(np.load(HERE / 'vit.npz')['mi'], (4, 5))]))
    mid, r = hair.head_fit(v); rng = np.random.default_rng(9); N = 3000
    body_at = Surface(v[kind], normal[kind]); ear = (abs(v[:, 0] - mid[0]) > r[0] * 1.0) & (v[:, 2] < mid[2] + .035); skull = kind & ~ear & (v[:, 2] > mid[2] - .13); head = Surface(v[skull], normal[skull])
    out = {'bob': hair.guides(v, True, n=N), 'curly': hair.guides(v, False, n=N, seed=373)}
    P = out['bob']; stub = np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1) < .09; P[stub] = P[rng.choice(np.flatnonzero(~stub), stub.sum())] + rng.normal(0, .0015, (stub.sum(), 1, 3))
    # Long: the bob without its cut, falling on over the shoulders and the back.
    P = hair.guides(v, True, n=N, seed=374); short = np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1) < .15; P[short] = P[rng.choice(np.flatnonzero(~short), short.sum())] + rng.normal(0, .0015, (short.sum(), 1, 3)); L = np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1); P = P[:, :20]; q = P[:, -1].copy(); d = unit(P[:, -1] - P[:, -3]); full = L > .16; steps = [P]
    layer = .010 + .020 * rng.random(N) ** 1.5; more = np.where(full, rng.normal(.27, .022, N).clip(.2, .33), 0) / 16; phase = rng.random(N) * 6.28; side = np.where(P[:, -1, 1] < mid[1] - .035, -1., 1.)
    for i in range(16):
        d = unit(.62 * d + .38 * np.array([0, 0, -1.]) + np.c_[.035 * np.sin(i * .8 + phase + q[:, 0] * 30) - .75 * np.sign(q[:, 0]) * np.clip((abs(q[:, 0]) - .070) / .04, 0, 1), .045 * side * (i < 7), np.zeros(N)]); a = q + d * more[:, None]
        b, m = body_at.push(a, layer); d = np.where((more > 0)[:, None], unit(b - q + 1e-9), d); q = b; steps.append(q[:, None].copy())
    out['long'] = np.concatenate(steps, 1)
    # Combed back to a tie. The hair stays close to the skull on its way.
    roots = hair.guides(v, True, n=N, seed=375)[:, 0]; u0 = unit((roots - mid) / r)
    def comb(tie, clear):
        T = unit((tie - mid) / r); u = np.linspace(0, 1, 13)[None, :, None]; dot = np.clip((u0 * T).sum(1), -.999, .999); w = np.arccos(dot)[:, None, None]
        q = (np.sin((1 - u) * w) * u0[:, None] + np.sin(u * w) * T) / np.sin(w); lift = clear * np.minimum(u[..., 0] * 6, 1) + .004 * np.sin(u[..., 0] * np.pi) * rng.random((N, 1))
        q = mid + q * r; q[:, 0] = roots
        for i in range(1, 13): q[:, i] = head.push(q[:, i], lift[:, i])[0]
        for _ in range(3):
            for _ in range(3): q[:, 1:-1] = .5 * q[:, 1:-1] + .25 * (q[:, :-2] + q[:, 2:])
            for i in range(1, 12): q[:, i] = head.push(q[:, i], .7 * lift[:, i])[0]
        q[:, 1:-1] = .5 * q[:, 1:-1] + .25 * (q[:, :-2] + q[:, 2:])
        return q
    angle, spread = rng.random(N) * 6.283, np.sqrt(rng.random(N)); disk = np.c_[np.cos(angle) * spread, np.sin(angle) * spread]
    tie = mid + r * unit(np.array([0, 1., .30])) + [0, .012, 0]; q = comb(tie, .0035 + .006 * rng.random((N, 1))); knot = tie + np.c_[disk[:, 0] * .010, np.zeros(N), disk[:, 1] * .010]
    q = np.concatenate([q[:, :-1], knot[:, None]], 1); tail = []; length = rng.normal(.36, .025, N).clip(.28, .42)
    for s in np.linspace(.06, 1, 15):
        run = s * length; back = .052 * (1 - np.exp(-run / .035)) + .012 * np.sin(run * 9); low = np.maximum(run - .035 * (1 - np.exp(-run / .035)), 0) - .010 * np.sin(np.minimum(run / .06, 1) * np.pi)
        wide = (.010 + .021 * np.sin(np.minimum(s * 1.25, 1) * np.pi * .62)) * (1 - .55 * max(s - .7, 0) / .3)
        a = tie + np.c_[disk[:, 0] * wide * 1.25 + .004 * np.sin(run * 22 + angle), back + disk[:, 1] * wide * .75, -low + disk[:, 1] * .006 * (1 - s)]; tail.append(body_at.push(a, .012 + .010 * (1 + disk[:, 1]))[0][:, None])
    out['ponytail'] = np.concatenate([q] + tail, 1)
    tie = mid + r * unit(np.array([0, 1., .62])) + [0, .004, .004]; q = comb(tie, .0035 + .006 * rng.random((N, 1))); axis = unit(np.array([0, 1., .55])); e1 = np.array([1., 0, 0]); e2 = np.cross(axis, e1); coil = []; mine = rng.random(N) * 6.283; way = np.where(rng.random(N) < .82, 1, -1)
    for s in np.linspace(0, 1, 15):
        big = angle + way * 5.4 * s; small = mine + 2.6 * s; R = .021 * min(1, .45 + s * 3); tube = .0165 * (.62 + .38 * spread) * min(1, .55 + 2 * s)
        radial = np.cos(big)[:, None] * e1 + np.sin(big)[:, None] * e2; coil.append((tie + axis * .020 + radial * (R + tube * np.cos(small))[:, None] + axis * (tube * np.sin(small))[:, None])[:, None])
    out['bun'] = np.concatenate([q[:, :-1]] + coil, 1)
    for name, P in out.items():
        P = even(to_game(P), dense={'long': 1.35, 'ponytail': 1.1}.get(name, 1)); axis = to_game(mid[None])[0]; flat = P.reshape(-1, 3); low = np.minimum(flat[:, 1], axis[1]); center = np.stack([np.full(len(flat), axis[0]), np.where(flat[:, 1] > axis[1], axis[1], low), np.where(flat[:, 1] > axis[1], axis[2], axis[2])], 1)
        if name in ('ponytail', 'bun'): knot = to_game(tie[None])[0]
        # How buried a point is: other hair near it that lies further out.
        outward = unit(flat - center); pick = rng.permutation(len(flat))[:15000]; tree = cKDTree(flat[pick]); d, i = tree.query(flat, k=24); rel = flat[pick][i] - flat[:, None]; above = ((rel * outward[:, None]).sum(2) > .002) & (d < .022); bury = above.sum(1) / 24
        k = Pack(points=K, guides=len(P)); k.head['at'] = k.floats(flat); k.head['bury'] = k.add(np.round(np.clip(bury * 1.5, 0, 1) * 255).astype('u1')[:, None]); k.head['length'] = round(float(np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1).mean()), 4); k.write(f'hair_{name}_{sex}')
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    _, part = connected_components(coo_matrix((np.ones(len(t) * 2), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), (len(p),) * 2), directed=False)
    brows, lashes = strands_of(p, t, part, np.bincount(part)[part]); print(sex, 'brow hairs', len(brows), 'lashes', len(lashes))
    k = Pack(points=8, guides=len(brows) + len(lashes), brows=len(brows)); k.head['at'] = k.floats(np.concatenate([brows, lashes]).reshape(-1, 3)); k.write(f'face_{sex}')

if __name__ == '__main__':
    OUT.mkdir(exist_ok=True); jobs = sys.argv[1:] or ['rig', 'body', 'clothes', 'hair']
    for sex in 'fm':
        if 'rig' in jobs: rig(sex)
        if 'body' in jobs: body(sex)
        if 'clothes' in jobs: clothes(sex)
        if 'hair' in jobs: styles(sex)
