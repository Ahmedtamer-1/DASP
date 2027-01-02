"""Opens the underarms of the packed hoodie: python3 underarm.py

styles.py blurs the shell it cuts tops from, which closed the narrow gap between the sleeves and the body of the hoodie up to
the armpit. With one sheet for both, a raised arm pulled out a wing of cloth. This cuts the sheet between them, sews an inner
wall into the sleeve and one into the side of the body, and lets each side follow its own bones. It changes
play/web/pack/hoodie_f.bin.gz and hoodie_m.bin.gz in place, and does nothing when they are open already.
"""
import gzip, json, struct, sys
from pathlib import Path
import numpy as np
from matplotlib.path import Path as Path2
from scipy.ndimage import gaussian_filter
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import splu
from scipy.spatial import Delaunay, cKDTree
sys.path.insert(0, str(Path(__file__).parent))
import wardrobe as W
from motion import BONES, B
from pack import Pack, OUT, soft_bones
# How high the slit reaches: his arms lie closer.
TOPS = {'f': .300, 'm': .245}
TOP, LOW, STEP = .300, .030, .0145
ARM = [i for i, b in enumerate(BONES) if 'Arm' in b or 'Hand' in b]

class Opened:
    def __init__(s, name):
        d = gzip.decompress((OUT / f'{name}.bin.gz').read_bytes()); n = struct.unpack_from('<I', d)[0]; s.head, s.blob = json.loads(d[4:4 + n]), d[4 + n:]
    def ints(s, v):
        at, n, kind, cols = v; size = int(kind[1]); b = np.frombuffer(s.blob, 'u1', n * cols * size, at).reshape(size, cols, n).astype(np.int64); z = sum(b[i] << 8 * i for i in range(size))
        x = np.cumsum((z >> 1) ^ -(z & 1), 1).T & (1 << 8 * size) - 1; return np.where(x >= 1 << 8 * size - 1, x - (1 << 8 * size), x) if kind[0] == 'i' else x
    def floats(s, v): return s.ints(v['q']) / 65535 * np.array(v['span']) + np.array(v['lo'])

def fade(lo, hi, x): t = np.clip((x - lo) / (hi - lo), 0, 1); return t * t * (3 - 2 * t)

def open_loops(t):
    """Open edges as closed lists of points, in the direction of the triangles."""
    e = np.r_[t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]; have = {(a, b) for a, b in e.tolist()}; after = {a: b for a, b in have if (b, a) not in have}; out = []
    while after:
        a, b = after.popitem(); loop = [a]
        while b != a: loop.append(b); b = after.pop(b)
        out.append(loop)
    return out

def operate(sex):
    global TOP
    TOP = TOPS[sex]
    o = Opened(f'hoodie_{sex}')
    if o.head.get('open'): return None
    v, drape, t, bones = o.floats(o.head['verts']), o.floats(o.head['drape']), o.ints(o.head['tris']), o.ints(o.head['bones'])
    # One point for each place, or the cut would end at seams.
    first, same = np.unique(np.round(v[:, :3], 5), axis=0, return_index=True, return_inverse=True)[1:]; same = same.ravel(); all_in = np.c_[v, drape, np.zeros((len(v), 22))]
    for k in range(4): np.add.at(all_in, (np.arange(len(v)), 9 + bones[:, k]), bones[:, 4 + k] / 255)
    x = all_in[first]; t = same[t]; t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]; hood = x[:, 3] < 0
    print(sex, len(v), 'points,', len(x), 'places, open edges', [len(l) for l in open_loops(t[~hood[t].any(1)])])
    r = Opened(f'rig_{sex}'); b = Opened(f'body_{sex}'); skin = b.floats(b.head['skin']); arm = skin[:, 3] > .5; sb = r.ints(r.head['skins']['shape']); sw = np.zeros((len(skin), 22))
    for k in range(4): np.add.at(sw, (np.arange(len(skin)), sb[:, k]), sb[:, 4 + k] / 255)
    ys = np.linspace(-.12, .33, 46); inner, outer = [], []
    for h in ys:
        m = np.abs(skin[:, 1] - h) < .016; a = np.abs(skin[m, 0]); inner.append(a[skin[m, 3] > .9].min() if (skin[m, 3] > .9).any() else .30); outer.append(a[skin[m, 3] < .1].max())
    inner, outer = gaussian_filter(np.array(inner), 1.5), gaussian_filter(np.array(outer), 1.5)
    mid = lambda y: np.interp(y, ys, (inner + outer) / 2); half = lambda y: np.interp(y, ys, np.clip((inner - outer) / 2 - .005, .004, .011)) * np.sqrt(np.clip((TOP - y) / .05, 0, 1))
    for side in (-1, 1):
        p = x[:, :3]; d = np.maximum(np.maximum(np.abs(p[:, 0] * side - mid(p[:, 1])) - np.maximum(half(p[:, 1]), 1e-4) * np.where(p[:, 1] < TOP, 1, 0), LOW - p[:, 1]), p[:, 1] - TOP)
        x, t = cut(x, t, -d); p = x[:, :3]
        loops = [l for l in open_loops(t) if (p[l, 0] * side > .08).all() and p[l, 1].min() > LOW - .004 and p[l, 1].max() < TOP + .01 and np.ptp(p[l, 1]) > .1]
        assert len(loops) == 1, [(len(l), p[l].min(0).round(3), p[l].max(0).round(3)) for l in open_loops(t)]
        x, t = wall(x, t, loops[0], side, mid, half)
    # Where the one sheet was hung, both sides start as sewn.
    near = fade(.045, .015, np.abs(np.abs(x[:, 0]) - mid(x[:, 1]))) * fade(TOP + .05, TOP, x[:, 1]) * (x[:, 3] >= 0); x[:, 6:9] += (x[:, :3] - x[:, 6:9]) * near[:, None]
    p = x[:, :3]; hood = x[:, 3] < 0; ax = np.abs(p[:, 0]); sleeve = (ax > mid(p[:, 1])) & ~hood; low = ~hood & (p[:, 1] < .36)
    # Each side follows the skin it lies on.
    w = x[:, 9:].copy()
    for part, mine in ((True, sleeve & low), (False, ~sleeve & low)):
        ids = np.flatnonzero((skin[:, 3] > .5) == part); dist, i = cKDTree(skin[ids, :3]).query(p[mine], 6); g = 1 / (dist + .004) ** 2; g /= g.sum(1, keepdims=True); new = (sw[ids[i]] * g[..., None]).sum(1)
        if part: new[:, [0] + list(range(14, 22))] = 0; new /= new.sum(1, keepdims=True)
        k = fade(.36, TOP - .02, p[mine, 1])[:, None]; w[mine] = w[mine] * (1 - k) + new * k
    w /= w.sum(1, keepdims=True); top4 = np.argsort(-w, 1)[:, :4]; q = np.take_along_axis(w, top4, 1); q /= q.sum(1, keepdims=True); q = np.round(q * 255).astype(int); q[:, 0] += 255 - q.sum(1)
    bones = soft_bones(p, t, np.c_[top4, q], 4)
    e = np.sort(np.r_[t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]], 1); _, n = np.unique(e, axis=0, return_counts=True); length = np.linalg.norm(p[e[:, 0]] - p[e[:, 1]], axis=1)
    print('  now', len(p), 'points', len(t), 'triangles, edges %.1f..%.1f mm' % (length.min() * 1e3, length.max() * 1e3), 'shared by', np.unique(n), 'open', [len(l) for l in open_loops(t)]); assert n.max() == 2
    k = Pack(name='hoodie', open=1); k.head['verts'] = k.floats(x[:, :6]); k.head['drape'] = k.floats(x[:, 6:9]); k.head['tris'] = k.add(t.astype('<u2')); k.head['bones'] = k.add(bones); return k, x, t, bones

def cut(x, t, d):
    """Keeps where `d` is negative. Points next to the cut move onto it, so that no slivers are left."""
    d = d.copy(); e = np.unique(np.sort(np.r_[t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]], 1), axis=0); e = e[(d[e[:, 0]] < 0) != (d[e[:, 1]] < 0)]; f = d[e[:, 0]] / (d[e[:, 0]] - d[e[:, 1]]); x = x.copy(); old = x.copy(); near = {}
    for (a, b), k in zip(e, f):
        for i, j, s in ((a, b, k), (b, a, 1 - k)):
            if s < .33 and s < near.get(i, (1,))[0]: near[i] = (s, j)
    for i, (s, j) in near.items(): x[i] = old[i] + (old[j] - old[i]) * s; d[i] = 0
    out, made = [], {}; x = list(x)
    def on(a, b):
        key = (min(a, b), max(a, b))
        if key not in made: k = d[a] / (d[a] - d[b]); made[key] = len(x); x.append(x[a] + (x[b] - x[a]) * k)
        return made[key]
    for tri in t:
        s = d[tri]
        if (s <= 0).all():
            if (s < 0).any(): out.append(tri)
            continue
        if (s >= 0).all(): continue
        poly = []
        for i in range(3):
            a, b = tri[i], tri[(i + 1) % 3]
            if d[a] <= 0: poly.append(a)
            if d[a] * d[b] < 0: poly.append(on(a, b))
        out += [[poly[0], poly[i], poly[i + 1]] for i in range(1, len(poly) - 1)]
    t = np.array(out); x = np.array(x); ids, t = np.unique(t, return_inverse=True); return x[ids], t.reshape(-1, 3)

def wall(x, t, loop, side, mid, half):
    """Fills the slit: up along the body from front to back, over the armpit, and down along the sleeve."""
    p = x[loop, :3]; y = p[:, 1]; on_arm = p[:, 0] * side > mid(y); tall = TOP - LOW
    # Flat coordinates: s goes from the foot of the body's wall (-1) over the armpit (0) to the foot of the sleeve's (1).
    s = np.where(on_arm, 1, -1) * (TOP - y).clip(0) / tall
    front = {}
    for a in (False, True):
        m = on_arm == a; zs = p[m, 2]; ym = y[m]; bins = np.linspace(LOW, TOP, 12); lo, hi = [], []
        # The front and the back edge, each by height.
        for c in bins:
            n = np.abs(ym - c) < .020
            if not n.any(): n = np.argsort(np.abs(ym - c))[:4]
            lo.append(zs[n].min()); hi.append(zs[n].max())
        front[a] = (bins, np.array(lo), np.array(hi))
    def span(a, y): b, lo, hi = front[a]; return np.interp(y, b, lo), np.interp(y, b, hi)
    u = np.empty(len(p))
    for i in range(len(p)): lo, hi = span(bool(on_arm[i]), y[i]); u[i] = (p[i, 2] - lo) / max(hi - lo, 1e-6)
    # The long sides run straight and in order, with a slight bulge; at the feet the loop rounds off as it does on the body.
    edge = y > LOW + .035; u = u.clip(0, 1); turn = int(np.flatnonzero(edge & ~np.roll(edge, 1))[0]); walk = np.roll(np.arange(len(p)), -turn); e = edge[walk]
    runs = [r for r in np.split(walk, np.flatnonzero(np.diff(e.astype(int))) + 1) if edge[r[0]]]; assert len(runs) == 2, [len(r) for r in runs]
    ends = (0, 1) if p[runs[0], 2].mean() < p[runs[1], 2].mean() else (1, 0)
    for m, end in zip(runs, ends):
        up = 1 if s[m[-1]] > s[m[0]] else -1; s[m] = np.sort(s[m])[::up]; s[m] = .5 * s[m] + .5 * np.linspace(s[m[0]], s[m[-1]], len(m))
        u[m] = end + (2 * end - 1) * .06 * (1 - s[m] ** 2)
    # Feet lie on an arc, so that the outline is convex all around and every edge of it gets a triangle.
    i = 0
    while i < len(walk):
        if e[i]: i += 1; continue
        j = i
        while j < len(walk) and not e[j]: j += 1
        run = np.r_[walk[i - 1], walk[i:j], walk[j % len(walk)]]; far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[run], axis=0), axis=1))]; far = far[1:-1] / far[-1]; a, b = run[0], run[-1]
        around = .5 - .5 * np.cos(np.pi * far); u[run[1:-1]] = u[a] + (u[b] - u[a]) * around; s[run[1:-1]] = s[a] + (s[b] - s[a]) * around + np.sign(s[a]) * .10 * np.sin(np.pi * far); i = j
    wide = .11; flat = np.c_[u * wide, s * tall]
    rows = int(round(2 * tall / (STEP * .87))); inside = []
    for r in range(1, rows):
        c = -1 + 2 * r / rows; cols = max(int(round(wide / STEP)), 3); inside += [((k + (.5 if r % 2 else 0)) / cols, c) for k in range(0 if r % 2 else 1, cols)]
    inside = np.array(inside); inside = inside[(inside[:, 0] > .04) & (inside[:, 0] < .96)]; g = np.c_[inside[:, 0] * wide, inside[:, 1] * tall]; border = Path2(flat); after = np.roll(flat, -1, 0)
    g = g[border.contains_points(g) & (cKDTree(flat).query(g)[0] > STEP * .55)]; half_way, reach = (flat + after) / 2, np.linalg.norm(after - flat, axis=1) / 2
    g = g[(np.linalg.norm(g[:, None] - half_way[None], axis=2) > reach * 1.05).all(1)]; n = len(loop); m = len(g)
    tri = Delaunay(np.r_[flat, g]).simplices; q = np.r_[flat, g]; area = lambda f: np.cross(q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]]); tri = tri[(np.abs(area(tri)) > 1e-9) & border.contains_points(q[tri].mean(1))]
    new = np.zeros((m, x.shape[1])); c = g[:, 1] / tall; a = c > 0; yy = TOP - np.abs(c) * tall
    for i in range(m):
        lo, hi = span(bool(a[i]), yy[i]); new[i, :3] = [side * (mid(yy[i]) + (1 if a[i] else -1) * half(yy[i])), yy[i], lo + (hi - lo) * g[i, 0] / wide]
    clear = cKDTree(p).query(new[:, :3])[0] > STEP * .4
    if not clear.all(): new, g, c, a, yy = new[clear], g[clear], c[clear], a[clear], yy[clear]; m = len(g); q = np.r_[flat, g]; tri = Delaunay(q).simplices; tri = tri[(np.abs(area(tri)) > 1e-9) & border.contains_points(q[tri].mean(1))]
    # Round over the armpit, and everything else carried over from the edge, changing evenly.
    e = np.unique(np.sort(np.r_[tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]], 1), axis=0); A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n + m, n + m)).tocsr(); L = (diags(np.asarray(A.sum(1)).ravel()) - A).tocsc(); held = x[loop].copy(); held[:, 6:9] -= held[:, :3]
    full = splu(L[n:, n:]).solve(-(L[n:, :n] @ held)); new[:, 3:] = full[:, 3:]; new[:, :3] += (full[:, :3] - new[:, :3]) * fade(.42, .12, np.abs(c))[:, None]; at = np.r_[held[:, :3], new[:, :3]]; soft = np.r_[np.zeros(n), fade(.16, .0, np.abs(c)) * .5]; D = diags(1 / np.asarray(A.sum(1)).ravel())
    for _ in range(6): at += soft[:, None] * (D @ (A @ at) - at)
    new[:, :3] = at[n:]; new[:, 6:9] += new[:, :3]; new[:, 3] = np.where(a, 1, 0)
    ids = np.r_[loop, np.arange(len(x), len(x) + m)]; add = ids[tri]
    have = {(i, j) for f in t for i, j in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0]))}; clash = sum((f[i], f[(i + 1) % 3]) in have for f in add for i in range(3))
    if clash > len(loop) / 2: add = add[:, ::-1]
    made = {frozenset(k) for f in add.tolist() for k in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0]))}; assert all(frozenset(k) in made for k in zip(loop, loop[1:] + loop[:1])), 'the wall leaves a hole'
    return np.r_[x, new], np.r_[t, add]

if __name__ == '__main__':
    for sex in 'fm':
        out = operate(sex)
        if not out: print(sex, 'is open already')
        elif '--dry' not in sys.argv: out[0].write(f'hoodie_{sex}')
