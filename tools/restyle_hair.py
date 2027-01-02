"""Restyles the packed hairstyles, so that they do not sit on the head like a wig.

    python tools/restyle_hair.py [style ...]

Starts every time from the packs of BASE in git, so running it twice gives the same hair. Roots stay where they are.
Hair gets lift at the roots, a part off the centre, locks, layers, waves, and a few strands around the face, and is then
kept off the skin. +y is up and -z the front, in metres.
"""
import gzip, json, struct, subprocess, sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parent.parent
PACKS = 'play/web/pack/'
BASE = '42edd97'


def smooth(a, b, x):
    q = np.clip((x - a) / (b - a), 0, 1)
    return q * q * (3 - 2 * q)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def read(raw):
    """The head of a pack, and a function that reads one of its lists of whole numbers."""
    raw = gzip.decompress(raw)
    k = struct.unpack('<I', raw[:4])[0]
    head, body = json.loads(raw[4:4 + k]), raw[4 + k:]

    def ints(v):
        at, n, t, c = v
        s = int(t[1])
        a = np.frombuffer(body[at:at + n * c * s], 'u1').reshape(s, c, n).astype(np.int64)
        z = sum(a[i] << (8 * i) for i in range(s))
        return (np.cumsum((z >> 1) ^ -(z & 1), 1) & ((1 << 8 * s) - 1)).T
    return head, ints


def points(ints, v):
    return ints(v['q'])[:, :3] / 65535 * np.array(v['span'])[:3] + np.array(v['lo'])[:3]


def packed(a, size):
    """Differences from one row to the next, zigzagged, each byte of them in a plane of its own."""
    bits = 8 * size
    d = np.diff(a.astype(np.int64), axis=0, prepend=0)
    d = (d + (1 << bits - 1)) % (1 << bits) - (1 << bits - 1)
    z = ((d << 1) ^ (d >> bits - 1)) & ((1 << bits) - 1)
    return b''.join(((z.T >> 8 * i) & 255).astype('u1').tobytes() for i in range(size))


def write(path, head, at, bury):
    g, n = at.shape[:2]
    flat = at.reshape(-1, 3)
    lo, span = flat.min(0), np.ptp(flat, axis=0)
    q = np.round((flat - lo) / span * 65535)
    head = dict(head, points=n, guides=g, length=round(float(np.median(lengths(at)[:, -1])), 4))
    head['at'] = {'q': [0, g * n, 'u2', 3], 'lo': [round(float(x), 7) for x in lo], 'span': [round(float(x), 7) for x in span]}
    head['bury'] = [g * n * 6, g * n, 'u1', 1]
    text = json.dumps(head, separators=(',', ':')).encode()
    text += b' ' * (-(len(text) + 4) % 8)
    body = packed(q, 2) + packed(np.round(bury.reshape(-1, 1) * 255), 1)
    path.write_bytes(gzip.compress(struct.pack('<I', len(text)) + text + body, 9, mtime=0))


def lengths(at):
    return np.concatenate((np.zeros((len(at), 1)), np.cumsum(np.linalg.norm(np.diff(at, axis=1), axis=2), 1)), 1)


def along(at, more, share, n):
    """The same hairs with `n` points, each ending at its `share` of its length. Past 1 they go on straight down."""
    s = lengths(at)
    to = np.linspace(0, 1, n)[None] * share[:, None] * s[:, -1:]
    out, extra = np.empty((len(at), n, 3)), np.empty((len(at), n))
    for i in range(len(at)):
        for c in range(3):
            out[i, :, c] = np.interp(to[i], s[i], at[i, :, c])
        extra[i] = np.interp(to[i], s[i], more[i])
    last = unit(at[:, -1] - at[:, -3])
    out += last[:, None] * np.maximum(to - s[:, -1:], 0)[..., None]
    return out, extra


class Skin:
    """The body without clothes, which hair has to stay out of."""
    def __init__(self, sex):
        head, ints = read((ROOT / PACKS / f'body_{sex}.bin.gz').read_bytes())
        p, t = points(ints, head['at']), ints(head['tris']).reshape(-1, 3)
        nor = np.zeros_like(p)
        face = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
        for k in range(3):
            np.add.at(nor, t[:, k], face)
        keep = (p[:, 1] > .25) & (np.linalg.norm(nor, axis=1) > 0)
        self.p, self.nor = p[keep], unit(nor[keep])
        top = self.p[np.argmax(self.p[:, 1])]
        out = self.nor[np.argmax(self.p[:, 1])] @ np.array([0, 1, 0])
        if out < 0:
            self.nor = -self.nor
        self.top, self.tree = top, cKDTree(self.p)
        self.scalp = ints(head['marks'])[keep, 2] / 255

    def outside(self, at, gap):
        """Moves points to at least `gap` from the skin, and evens the hairs out after it."""
        for _ in range(4):
            d, i = self.tree.query(at[:, 1:], k=4)
            w = 1 / (d + .001)
            w /= w.sum(-1, keepdims=True)
            off = ((at[:, 1:, None] - self.p[i]) * self.nor[i]).sum(-1)
            short = np.maximum(gap[:, 1:] - (off * w).sum(-1), 0) * (d[..., 0] < .04)
            push = (self.nor[i] * w[..., None]).sum(-2) * short[..., None]
            push[:, 1:-1] = (push[:, :-2] + 2 * push[:, 1:-1] + push[:, 2:]) / 4
            at[:, 1:] += push
        return at


def locks(at, count, rng):
    """Which lock each hair belongs to: those that start and end close to each other. Returns the hair in the middle."""
    feel = np.concatenate((at[:, 0] * 1.6, at[:, at.shape[1] // 2], at[:, -1] * .7), 1)
    pick = rng.choice(len(at), count, replace=False)
    for _ in range(4):
        which = cKDTree(feel[pick]).query(feel)[1]
        mean = np.stack([feel[which == k].mean(0) if (which == k).any() else feel[pick[k]] for k in range(count)])
        pick = cKDTree(feel).query(mean)[1]
    return which, pick


def part_at(at, x, middle):
    """Moves the part sideways to `x`: hairs between it and the old one are combed the other way."""
    r = at[:, 0]
    flip = np.flatnonzero((r[:, 0] > 0) & (r[:, 0] < x) & (r[:, 2] < middle + .035) & (at[:, 6, 0] > r[:, 0]))
    other = np.flatnonzero((at[:, 6, 0] < r[:, 0]) & (r[:, 0] < 0) & (r[:, 0] > -.03) & (r[:, 2] < middle + .05))
    if not len(flip) or not len(other):
        return at
    near = other[cKDTree(r[other][:, 1:]).query(r[flip][:, 1:])[1]]
    path, s = at[near].copy(), lengths(at[near])
    at[flip] = path + (r[flip] - r[near])[:, None] * np.exp(-s / .05)[..., None]
    return at


def restyle(name, sex, at, bury, skin, rng):
    o = STYLES[name]
    g = len(at)
    c = np.array([0, skin.top[1] - .105, np.median(at[:, 0, 2])])
    if o['part']:
        at = part_at(at, o['part'], c[2])
    which, pick = locks(at, o['locks'], rng)
    a_lock = rng.random((o['locks'], 6))[which]
    a_hair = rng.random((g, 4))
    root = at[:, 0].copy()
    high = smooth(c[1] + .005, c[1] + .085, root[:, 1])
    front = smooth(c[2] - .005, c[2] - .06, root[:, 2])

    # Layers: every lock has a length of its own, and the hair of the top and around the face is cut shorter.
    share = 1 - o['layers'] * (.55 * a_lock[:, 0] + .45 * high * a_lock[:, 1]) - o['ends'] * a_hair[:, 0] ** 2
    share -= o['frame'] * front * high * (.6 + .4 * a_lock[:, 2])
    at, bury = along(at, bury, share * o['long'], o['points'])
    s = lengths(at)
    n = at.shape[1]
    t = np.linspace(0, 1, n)[None]

    # Hairs of a lock draw together towards its end.
    mid = at[pick][which]
    at += (mid - at) * (o['clump'] * smooth(.15, 1, t) * (.6 + .4 * a_lock[:, 3:4]))[..., None]

    # Lift: hair leaves the head before it falls. `out` points away from the head, and sideways further down.
    from_c = at - c
    from_c[..., 1] = np.maximum(from_c[..., 1], 0)
    out = unit(from_c)
    lift = o['lift'] * (.35 + .65 * high[:, None]) * (.65 + .7 * a_lock[:, 4:5]) * (1 - np.exp(-s / .018))
    lift *= 1 - o['settle'] * smooth(.05, .20, s)
    at += out * lift[..., None]

    # Waves, in step within a lock, that grow towards the ends. They go outwards from where the hair was, never inwards.
    dirs = unit(np.gradient(at, axis=1))
    side = unit(np.cross(dirs, out))
    turn = 2 * np.pi * (s / (o['wave'] * (.8 + .4 * a_lock[:, 5:6])) + a_lock[:, 0:1] + .10 * a_hair[:, 1:2])
    size = o['swing'] * smooth(*o['from'], s) * (.7 + .6 * a_lock[:, 1:2])
    hand = np.where(a_lock[:, 2:3] < .5, -1, 1)
    at += side * (size * np.sin(turn) * hand)[..., None] + out * (size * (.75 + .75 * np.cos(turn)))[..., None]

    # The ends turn, some in and some out.
    bend = o['flip'] * smooth(.70, 1, t) ** 2 * (a_lock[:, 3:4] * 1.5 - .4)
    at += out * bend[..., None]

    if o['clear']:
        # Curls that would hang over the face take the shape of the nearest one that does not, and end above the brows.
        def face(p):
            return (p[..., 2] < c[2] - .050) & (p[..., 1] < c[1] + .050) & (abs(p[..., 0]) < .070)
        bad = np.flatnonzero(face(at).any(1))
        good = np.setdiff1d(np.arange(g), bad)
        near = good[cKDTree(at[good, 0]).query(at[bad, 0], k=6)[1][np.arange(len(bad)), rng.integers(0, 6, len(bad))]]
        at[bad] = at[near] + (at[bad, :1] - at[near, :1])
        over = face(at)
        end = np.where(over.any(1), np.maximum(over.argmax(1), 10), n - 1)
        at, bury = along(at, bury, np.where(over.any(1), .72 + .28 * a_hair[:, 2], 1) * lengths(at)[np.arange(g), end] / lengths(at)[:, -1], n)
    if o['edge']:
        at, bury = soft_edge(at, bury, o['edge'], skin, rng)
    if o['wisps'] and sex == 'f':
        at, bury = wisps(at, bury, o['wisps'], c, rng)
    s = lengths(at)
    at = skin.outside(at, .0035 * (1 - np.exp(-s / .01)))
    if name != 'curly':
        for _ in range(3 if name == 'bob' else 1):   # No hair has a sharp corner.
            at[:, 1:-1] = (at[:, :-2] + 2 * at[:, 1:-1] + at[:, 2:]) / 4
    return at, bury


def soft_edge(at, bury, much, skin, rng):
    """Short fine hairs along the hairline, where the scalp would end in a jagged edge. They take the place of hairs
    from the middle of the head, which are not missed."""
    n = at.shape[1]
    r = at[:, 0].copy()
    inner = cKDTree(r).query_ball_point(r, .012, return_length=True)
    take = rng.choice(np.flatnonzero(inner > np.median(inner)), much, replace=False)
    edge = np.flatnonzero((skin.scalp > np.where(skin.p[:, 2] < 0, .30, .04)) & (skin.scalp < .85))
    one = rng.choice(edge, much)
    two = edge[cKDTree(skin.p[edge]).query(skin.p[one], k=4)[1][np.arange(much), rng.integers(1, 4, much)]]
    new = skin.p[one] + (skin.p[two] - skin.p[one]) * rng.random((much, 1))
    stay = np.setdiff1d(np.arange(len(at)), take)
    near = stay[cKDTree(r[stay]).query(new)[1]]
    whole = rng.uniform(.012, .034, much)[:, None]
    for m, i in enumerate(take):
        src = at[near[m]].copy()
        s = lengths(src[None])[0]
        to = np.linspace(0, min(whole[m, 0], s[-1]), n)
        path = np.stack([np.interp(to, s, src[:, c]) for c in range(3)], 1)
        at[i] = path + (new[m] - r[near[m]]) * np.exp(-to / .05)[:, None]
        bury[i] = 0
    return at, bury


def wisps(at, bury, long, c, rng):
    """A few fine strands that came loose in front of the ears and fall along the face."""
    n = at.shape[1]
    r = at[:, 0]
    t = np.linspace(0, 1, n)
    for side in (-1, 1):
        for up, much, size in ((.045, 1, 8), (.030, .62, 6), (.058, .8, 4)):
            want = np.array([side * .064, c[1] + up, c[2] - .052])
            near = np.argsort(np.linalg.norm(r - want, axis=1))[:size]
            whole = long * much * rng.uniform(.85, 1.1)
            phase = rng.uniform(0, 6.3)
            for i in near:
                s = whole * rng.uniform(.75, 1.05) * t
                x = side * (.010 * np.sin(np.minimum(s / .09, 1) * 2.4) + .0035 * np.sin(s * 62 + phase) * smooth(.02, .08, s))
                y = .006 * np.sin(np.pi * np.minimum(s / .016, 1)) - s * smooth(-.004, .030, s)
                z = -.010 * (1 - np.exp(-s / .03)) + .006 * np.cos(s * 62 + phase) * smooth(.02, .08, s)
                spread = (rng.random(3) - .5) * .004
                start = r[near].mean(0) - r[i]
                at[i] = r[i] + np.stack((x, y, z), 1) + (start * .75)[None] * smooth(0, .5, t)[:, None] + spread[None] * t[:, None]
                bury[i] = 0
    return at, bury


PLAIN = dict(part=0, points=20, locks=170, long=1.0, layers=.0, ends=.05, frame=.0, clump=.35, lift=.006, settle=.5,
             wave=.10, swing=.0, flip=.0, wisps=0, edge=0, clear=False)
PLAIN['from'] = (.03, .20)
STYLES = {
    'bob': dict(PLAIN, part=.019, points=24, locks=210, layers=.07, ends=.03, frame=.08, clump=.22, lift=.014, wave=.125, swing=.0055, flip=-.016),
    'long': dict(PLAIN, part=.019, points=32, locks=190, layers=.22, ends=.08, frame=.20, clump=.42, lift=.016, wave=.125, swing=.012, flip=.014),
    'curly': dict(PLAIN, points=40, clear=True, locks=420, long=1.45, layers=.22, ends=.12, clump=.62, lift=.010, settle=.0, wave=.030, swing=.0062, edge=300),
    'ponytail': dict(PLAIN, points=32, locks=150, layers=.16, ends=.08, clump=.30, lift=.005, wave=.14, swing=.011, flip=.010, wisps=.17, edge=420),
    'bun': dict(PLAIN, points=24, locks=150, ends=.02, clump=.15, lift=.005, wisps=.15, edge=420),
}
STYLES['curly']['from'] = (.004, .03)
STYLES['ponytail']['from'] = (.16, .34)

if __name__ == '__main__':
    for sex in 'fm':
        skin = Skin(sex)
        for name in sys.argv[1:] or STYLES:
            file = f'hair_{name}_{sex}.bin.gz'
            head, ints = read(subprocess.run(['git', 'show', f'{BASE}:{PACKS}{file}'], cwd=ROOT, capture_output=True, check=True).stdout)
            shape = (head['guides'], head['points'])
            at, bury = points(ints, head['at']).reshape(*shape, 3), ints(head['bury']).reshape(shape) / 255
            new, bury = restyle(name, sex, at.copy(), bury, skin, np.random.default_rng(372))
            assert np.isfinite(new).all() and (abs(new[:, 0] - at[:, 0]).max(1) > 1e-6).sum() <= STYLES[name]['edge'], 'the roots have to stay'
            write(ROOT / PACKS / file, head, new, bury)
            again, ints = read((ROOT / PACKS / file).read_bytes())
            assert abs(points(ints, again['at']).reshape(new.shape) - new).max() < 2e-5, 'the pack has to read back the same'
            print(file, 'length %.0f mm' % (again['length'] * 1000), '%d KB' % ((ROOT / PACKS / file).stat().st_size // 1024))
