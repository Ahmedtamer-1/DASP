"""Writes play/web/rig_f.bin and rig_m.bin: the skeleton, skin weights, and motion clips of both bodies.

    python3 motion.py path/to/ara3d/dist/index.js

The skeleton is in rig.npz and the rest body it belongs to in vit.npz. Both game bodies share that
body's vertex order, so the joints are carried over with the skin around them. Weights come from heat
diffusion over the skin. The clips are CMU motion capture, see MOTION.md. The package they are read from
is only searched for its data, never run.

Layout: u32 length of a JSON head, the head, then the arrays it points at, each 4-byte aligned.
"""
import base64, json, re, struct, sys
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import splu
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
WEB = HERE.parents[2] / 'play/web'
BONES = ['Hips', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head',
         'LeftShoulder', 'LeftArm', 'LeftForeArm', 'LeftHand', 'RightShoulder', 'RightArm', 'RightForeArm', 'RightHand',
         'LeftUpLeg', 'LeftLeg', 'LeftFoot', 'LeftToeBase', 'RightUpLeg', 'RightLeg', 'RightFoot', 'RightToeBase']
PARENT = [-1, 0, 1, 2, 3, 4, 3, 6, 7, 8, 3, 10, 11, 12, 0, 14, 15, 16, 0, 18, 19, 20]
FLOOR = -.898
B = {n: i for i, n in enumerate(BONES)}
FPS = 30

# --- Quaternions, xyzw ---------------------------------------------------------------------------
def mul(a, b):
    ax, ay, az, aw = np.moveaxis(a, -1, 0); bx, by, bz, bw = np.moveaxis(b, -1, 0)
    return np.stack([aw*bx+ax*bw+ay*bz-az*by, aw*by-ax*bz+ay*bw+az*bx, aw*bz+ax*by-ay*bx+az*bw, aw*bw-ax*bx-ay*by-az*bz], -1)
def conj(a): return a * [-1, -1, -1, 1]
def turn(q, v):
    u = q[..., :3]; t = 2 * np.cross(u, v); return v + q[..., 3:] * t + np.cross(u, t)
def unit(a): return a / np.linalg.norm(a, axis=-1, keepdims=True)
def arc(a, b):
    a, b = unit(np.asarray(a, float)), unit(np.asarray(b, float)); return unit(np.r_[np.cross(a, b), 1 + a @ b])
HALF_TURN = lambda q: q * [-1, 1, -1, 1]              # From a body facing +Z to one facing -Z.

# --- Skin ----------------------------------------------------------------------------------------
def to_game(p): return np.stack([-p[..., 0], p[..., 2] - .9, p[..., 1]], -1)
def segment_distance(p, a, b):
    d = b - a; t = np.clip(((p - a) @ d) / max(d @ d, 1e-9), 0, 1); return np.linalg.norm(p - a - t[:, None] * d, axis=1)

def heat_weights(v, tris, heads):
    """Bone heat after Baran and Popovic: warmth flows over the skin from the closest bone."""
    n = len(v); tail = {'Head': [0, .30, .02], 'LeftHand': None, 'RightHand': None}
    ends = {}
    for i, b in enumerate(BONES):
        kids = [k for k in range(len(BONES)) if PARENT[k] == i]
        ends[b] = [heads[k] for k in kids] or [heads[i] + (np.array(tail['Head']) if b == 'Head' else (heads[i] - heads[PARENT[i]]) * (.8 if 'Hand' in b else .6))]
    # The hip joints lie beside the pelvis bone, so the pelvis reaches out to them.
    d = np.stack([np.min([segment_distance(v, heads[i], e) for e in ends[b]], 0) for i, b in enumerate(BONES)], 1)
    d[:, B['Hips']] = np.minimum(d[:, B['Hips']], d[:, B['Hips']])
    for s, x in (('Left', -1), ('Right', 1)):          # A limb never warms the other side.
        for b in BONES:
            if b.startswith(s): d[v[:, 0] * x < -.02, B[b]] += .5
    near = d.min(1); p = (d <= near[:, None] * 1.0001).astype(float); p /= p.sum(1, keepdims=True)
    a, b, c = v[tris[:, 0]], v[tris[:, 1]], v[tris[:, 2]]; I, J, W = [], [], []
    for (i, j, k), (p0, p1, p2) in (((0, 1, 2), (a, b, c)), ((1, 2, 0), (b, c, a)), ((2, 0, 1), (c, a, b))):
        e, f = p0 - p2, p1 - p2; cot = (e * f).sum(1) / np.maximum(np.linalg.norm(np.cross(e, f), axis=1), 1e-9)
        w = np.clip(cot, .02, 10) / 2; I += [tris[:, i], tris[:, j]]; J += [tris[:, j], tris[:, i]]; W += [w, w]
    L = coo_matrix((np.concatenate(W), (np.concatenate(I), np.concatenate(J))), (n, n)).tocsr()
    area = np.zeros(n); q = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 6
    for k in range(3): np.add.at(area, tris[:, k], q)
    heat = area / np.maximum(near, .012) ** 2 * .9 + 1e-12
    w = splu((diags(np.asarray(L.sum(1)).ravel() + heat) - L).tocsc()).solve(heat[:, None] * p)
    return np.maximum(w, 0) / np.maximum(w.sum(1, keepdims=True), 1e-9)

def pack(w):
    """The four strongest bones of every vertex: indices, then weights that add up to 255."""
    top = np.argsort(-w, 1)[:, :4]; q = np.take_along_axis(w, top, 1); q[q < .012] = 0; q /= q.sum(1, keepdims=True)
    b = np.floor(q * 255).astype(int); b[:, 0] += 255 - b.sum(1); return np.hstack([top, b]).astype('u1')

def facing(v, tris):
    """Normals, shared by points in the same place."""
    _, same = np.unique(v.round(5), axis=0, return_inverse=True); same = same.ravel(); n = np.zeros((same.max() + 1, 3))
    f = np.cross(v[tris[:, 1]] - v[tris[:, 0]], v[tris[:, 2]] - v[tris[:, 0]])
    for k in range(3): np.add.at(n, same[tris[:, k]], f)
    n = n[same]; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)

def fit(points, normals, body, body_normals, w, k=80):
    """Weights for a garment. Skin that faces the same way counts most: the underside of a sleeve is
    close to the ribs, but it belongs to the arm."""
    d, i = cKDTree(body).query(points, k=k); same = np.clip((body_normals[i] * normals[:, None]).sum(2), 0, 1) ** 2 + .004
    g = same / (d + .006) ** 3; g /= g.sum(1, keepdims=True); return (w[i] * g[..., None]).sum(1)

def carry(points, body, w, k=6, only=None):
    """Weights for something worn, from the skin next to it."""
    ids = np.arange(len(body)) if only is None else np.flatnonzero(only)
    d, i = cKDTree(body[ids]).query(points, k=k); g = 1 / (d + .004) ** 2; g /= g.sum(1, keepdims=True); return (w[ids[i]] * g[..., None]).sum(1)

def smooth(w, tris, rounds):
    n = len(w); e = np.r_[tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]
    A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)).tocsr(); A = ((A + A.T) > 0).astype(float); s = np.maximum(np.asarray(A.sum(1)), 1)
    for _ in range(rounds): w = .4 * w + .6 * np.asarray(A @ w) / s
    return w

# --- Motion --------------------------------------------------------------------------------------
def recordings(path):
    """Finds the baked CMU clips in the ara3d bundle, as data."""
    s = Path(path).read_text(encoding='utf8'); out = {}
    row = re.compile(r'(\w+):\{duration:([\d.]+),loop:!([01])(?:,travel:\[([^\]]*)\])?,frames:(\d+),bones:\[([^\]]*)\],rot:`([^`]*)`,hips:`([^`]*)`,dir:(\{.*?\]\}),bias:(\{.*?\]\})')
    def table(t): return {k: [float(x) for x in v.split(',')] for k, v in re.findall(r'(\w+):\[([^\]]*)\]', t)}
    for m in row.finditer(s):
        bones = m[6].replace('`', '').split(','); n = int(m[5])
        out[m[1]] = dict(time=float(m[2]), loop=m[3] == '0', travel=[float(x) for x in (m[4] or '0,0,0').split(',')], bones=bones, dir=table(m[9]), bias=table(m[10]),
                         rot=np.frombuffer(base64.b64decode(m[7]), '<i2').reshape(n, len(bones), 4) / 32767, hips=np.frombuffer(base64.b64decode(m[8]), '<i2').reshape(n, 3) / 1e4)
    return out

def retarget(c, heads):
    """World turn of every bone away from the standing body, frame by frame."""
    n = len(c['rot']); w = np.tile([0., 0, 0, 1], (n, len(BONES), 1))
    for k, b in enumerate(c['bones']):
        i = B[b]; q = HALF_TURN(unit(c['rot'][:, k]))
        if b in c['bias']: q = mul(q, np.broadcast_to(HALF_TURN(np.array(c['bias'][b])), q.shape))
        if b in c['dir']:
            kid = next((j for j in range(len(BONES)) if PARENT[j] == i), None); rest = heads[kid] - heads[i] if kid is not None else heads[i] - heads[PARENT[i]]
            to = np.array(c['dir'][b]) * [-1, 1, -1]; q = mul(q, np.broadcast_to(arc(rest, to), q.shape))
        w[:, i] = q
    for s in ('Left', 'Right'): w[:, B[s + 'ToeBase']] = w[:, B[s + 'Foot']]
    return unit(w)

def solve(w, hips, heads):
    """Where the joints are."""
    p = np.zeros((len(w), len(BONES), 3)); p[:, 0] = hips
    for i in range(1, len(BONES)): p[:, i] = p[:, PARENT[i]] + turn(w[:, PARENT[i]], np.broadcast_to(heads[i] - heads[PARENT[i]], (len(w), 3)))
    return p

def local(w):
    out = w.copy()
    for i in range(1, len(BONES)): out[:, i] = mul(conj(w[:, PARENT[i]]), w[:, i])
    out = unit(out)
    for i in range(1, len(out)): out[i] *= np.where((out[i] * out[i - 1]).sum(-1, keepdims=True) < 0, -1, 1)
    return out

def resample(a, count, spin=False):
    t = np.linspace(0, len(a) - 1, count); i = np.minimum(t.astype(int), len(a) - 2); f = (t - i).reshape(-1, *[1] * (a.ndim - 1)); b = a[i + 1]
    if spin: b = b * np.where((a[i] * b).sum(-1, keepdims=True) < 0, -1, 1)
    o = a[i] * (1 - f) + b * f; return unit(o) if spin else o

def clip(c, heads, soles, name, cut=None):
    w, at = retarget(c, heads), c['hips'] * [-1, 1, -1]; leg = heads[B['Hips']][1] - FLOOR
    if cut: a, b = [round(x / c['time'] * (len(w) - 1)) for x in cut]; w, at = w[a:b + 1], at[a:b + 1]
    time = c['time'] if not cut else cut[1] - cut[0]
    hips = np.stack([at[:, 0] * leg, (at[:, 1] - 1) * leg + heads[0][1], at[:, 2] * leg + heads[0][2]], -1)
    def points(w, hips):
        p = solve(w, hips, heads); return np.stack([p[:, B[s + 'Foot']] + turn(w[:, B[s + 'Foot']], np.broadcast_to(soles[s][k] - heads[B[s + 'Foot']], (len(w), 3))) for s in ('Left', 'Right') for k in (0, 1)], 1)
    pts = points(w, hips); low = pts[..., 1].min(1); hips[:, 1] += FLOOR - np.percentile(low, 4 if c['loop'] else 10); pts = points(w, hips); dt = time / (len(w) - 1)
    down = pts[..., 1] < FLOOR + .035; v = np.gradient(pts, dt, axis=0)
    speed = 0.
    if c['loop']:
        still = pts[..., 1] < FLOOR + .015; speed = float(np.median(v[..., 2][still]))
        roll = -1; on = down[:, :2].any(1)[:-1]       # Phase 0 is where the left foot lands.
        starts = [i for i in range(len(on)) if on[i] and not on[i - 1]]; roll = max(starts, key=lambda i: sum(on[(i + k) % len(on)] for k in range(12)))
        r = lambda a: np.concatenate([np.roll(a[:-1], -roll, 0), a[roll:roll + 1]]); w, hips, down = r(w), r(hips), r(down)
    count = max(2, round(time * FPS) + 1); l = resample(local(w), count, True)
    flags = np.stack([down[np.minimum(np.round(np.linspace(0, len(w) - 1, count)).astype(int), len(w) - 1), k] for k in range(4)], 1)
    print(f'  {name:8} {count:3} frames {time:.2f} s, feet pass at {speed:.2f} m/s (recorded {c["travel"][2]:.2f}), down {"".join("#" if f[:2].any() else "." for f in flags)} / {"".join("#" if f[2:].any() else "." for f in flags)}')
    return dict(name=name, time=time, loop=c['loop'], speed=speed, frames=count), l, (resample(hips, count) - heads[0]), flags

def main(bundle):
    source = recordings(bundle); vit, rig = np.load(HERE / 'vit.npz'), np.load(HERE / 'rig.npz')
    v0 = to_game(vit['v'].astype(float)); quads = vit['F']; tris = np.r_[quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]
    names = [str(n).split(':')[1] for n in rig['names']]; h0 = to_game(np.array([rig['h'][names.index(b)] for b in BONES]))
    _, part = connected_components(coo_matrix((np.ones(len(tris) * 2), (np.r_[tris[:, 0], tris[:, 1]], np.r_[tris[:, 1], tris[:, 2]])), (len(v0),) * 2), directed=False)
    skin = part == np.bincount(part).argmax(); index = np.cumsum(skin) - 1; own = tris[skin[tris].all(1)]
    base = np.zeros((len(v0), len(BONES))); base[skin] = heat_weights(v0[skin], index[own], h0); base[~skin, B['Head']] = 1      # Eyes, teeth, and tongue.
    print('skin', skin.sum(), 'loose', (~skin).sum())
    for sex in 'fm':
        raw = (WEB / f'{sex}.bin').read_bytes(); nv, k = struct.unpack('<II', raw[:8]); a = np.frombuffer(raw, '<f4', nv * 7, 8).reshape(nv, 7); drift = np.frombuffer(raw, 'u1', nv * 28, 8).reshape(nv, 28)[:, 27]
        body = a[:len(v0), :3].astype(float); faces = np.frombuffer(raw, '<u4', k, 8 + nv * 28).reshape(-1, 3); tree = cKDTree(v0[skin]); heads = np.zeros((len(BONES), 3))
        for i, h in enumerate(h0):                     # The skin around a joint says where it went.
            j = np.flatnonzero(skin)[tree.query(h, 220)[1]]; p, q = v0[j], body[j]; pc, qc = p.mean(0), q.mean(0); U, S, V = np.linalg.svd((p - pc).T @ (q - qc)); D = np.diag([1, 1, np.sign(np.linalg.det(V.T @ U.T))]); heads[i] = V.T @ D @ U.T @ (h - pc) * (S[:2].sum() + S[2] * D[2, 2]) / ((p - pc) ** 2).sum() + qc
        for l, r in ((x, x.replace('Left', 'Right')) for x in BONES if x.startswith('Left')):   # Recordings expect an even skeleton.
            m = (heads[B[l]] + heads[B[r]] * [-1, 1, 1]) / 2; heads[B[l]], heads[B[r]] = m, m * [-1, 1, 1]
        heads[:6, 0] = 0
        w = np.zeros((nv, len(BONES))); w[:len(v0)] = base; rest = np.arange(nv) >= len(v0); worn = rest & (a[:, 1] < .56); w[worn] = carry(a[worn, :3], body, base); w[rest & ~worn, B['Head']] = 1; w[drift > 0] = 0; w[drift > 0, B['Head']] = 1
        out, blob = dict(bones=BONES, parent=PARENT, clips=[], skins={}), bytearray()
        def add(x): x = np.ascontiguousarray(x); at = len(blob); blob.extend(x.tobytes()); blob.extend(b'\0' * (-len(blob) % 4)); return [at, int(x.size)]
        out['joints'] = add(heads.astype('<f4')); mark = pack(w); last = np.flatnonzero(mark[:, 0] != B['Head']).max() + 1; out['skins']['body'] = add(mark[:last])   # Everything after that is hair, on the head.
        cl = (WEB / f'clothes_{sex}.bin').read_bytes(); n = struct.unpack('<I', cl[:4])[0]; head = json.loads(cl[4:4 + n]); at = 4 + n; get = lambda r, t: np.frombuffer(cl, t, r[1], at + r[0])
        arms = get(head['arms'], 'u1')[:len(v0)] > 127
        sk = get(head['skin']['verts'], '<f4').reshape(-1, 4); ws = np.where(sk[:, 3:] > .5, carry(sk[:, :3], body, base, only=arms), carry(sk[:, :3], body, base, only=~arms)); out['skins']['shape'] = add(pack(ws))
        for g in head['garments']:
            p = get(g['verts'], '<f4').reshape(-1, 6)[:, :3].astype(float); t = get(g['tris'], '<u2').reshape(-1, 3).astype(int)
            if g['slot'] == 'hair': x = np.eye(len(BONES))[np.full(len(p), B['Head'])]
            else:
                x = fit(p, facing(p, t), body[skin], facing(body, own)[skin], base[skin])
                if g['slot'] == 'top': x = smooth(x, t, 4)
                if g['slot'] == 'shoes': x = smooth(x, t, 3)
            out['skins'][g['name']] = add(pack(x))
        wr = (WEB / 'wardrobe.bin').read_bytes(); at2 = 0
        for name in ('worn_tights', 'worn_skirt', 'worn_tank') if sex == 'f' else ():
            n, k = struct.unpack_from('<II', wr, at2); p = np.frombuffer(wr, '<f4', n * 8, at2 + 8).reshape(n, 8)[:, :3].astype(float); at2 += 8 + n * 32 + k * 4; out['skins'][name] = add(pack(carry(p, body, base, 8)))
        # Heel and ball of each foot, on the floor.
        soles = {}
        for s in ('Left', 'Right'):
            f = body[np.isin(base[:len(v0)].argmax(1), [B[s + 'Foot'], B[s + 'ToeBase']])]; back, front = f[:, 2].max(), f[:, 2].min(); x = f[:, 0].mean(); toe = heads[B[s + 'ToeBase']]
            soles[s] = np.array([[heads[B[s + 'Foot']][0], FLOOR, back - .025], [toe[0], FLOOR, toe[2]], [toe[0], FLOOR, front + .01]])
        out['soles'] = add(np.concatenate([soles['Left'], soles['Right']]).astype('<f4'))
        print(sex, 'joints', {b: heads[B[b]].round(3).tolist() for b in ('Hips', 'LeftArm', 'LeftHand', 'LeftUpLeg', 'LeftLeg', 'LeftFoot', 'LeftToeBase')})
        for name, key, cut in (('idle', 'turn_left_45', (0, .20)), ('walk', 'walk', None), ('run', 'run', None)):
            info, l, hips, flags = clip(source[key], heads, soles, name, cut); info.update(rot=add(np.round(l * 32767).astype('<i2')), hips=add(hips.astype('<f4')), down=add(flags.astype('u1'))); out['clips'].append(info)
        text = json.dumps(out, separators=(',', ':')).encode(); text += b' ' * (-len(text) % 4); (WEB / f'rig_{sex}.bin').write_bytes(struct.pack('<I', len(text)) + text + blob); print(sex, len(blob) // 1024, 'KB')

if __name__ == '__main__': main(sys.argv[1])
