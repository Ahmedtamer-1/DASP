"""Writes play/web/pack/idle_f.bin.gz and idle_m.bin.gz: how people stand when nothing happens.

    python3 idle.py path/to/staystill.zip

The recordings are from StayStill (MIT), see MOTION.md. `LIFE` are stretches of people who were only asked to wait, and `ACTS`
are single gestures. Both are turned into world turns away from a body standing upright, which `dasp.anim` lays over its
own stance. Legs are left out: the feet stay planted and the legs are solved.
"""
import json, re, struct, sys, gzip, zipfile
from pathlib import Path
import numpy as np
from scipy.signal import butter, sosfiltfilt
from scipy.spatial.transform import Rotation as R
sys.path.insert(0, str(Path(__file__).parent))
from motion import BONES, PARENT, B, local, resample
from pack import Pack, OUT
FPS = 30; KEEP = 15
# Person, first frame, seconds. Chosen for quiet feet, arms at the sides, and different temperaments.
LIFE = [(25, 840, 15), (30, 2520, 15), (19, 1800, 15), (11, 1740, 15), (34, 1200, 15), (48, 0, 15)]
# What kind of gesture it is, see `dasp.anim.Act`, and its recording.
ACTS = [('glance', 'l_aro_2_22'), ('glance', 'l_aro_1_22'), ('glance', 'l_up_1_22'), ('glance', 'lb_rig_2_22'), ('glance', 'lb_lef_2_07'),
        ('fidget', 'sc_hea_2_25'), ('fidget', 'sc_hea_2_17'), ('fidget', 't_fac_2_48'), ('fidget', 'sc_arm_2_00'), ('fidget', 'sc_eye_1_24'), ('fidget', 'l_wat_2_30'),
        ('stretch', 'st_arm_1_38'), ('stretch', 'st_bac_2_24'), ('check', 'l_sho_2_24'), ('check', 'l_dow_2_36')]
NAMES = ['Hips', 'LeftUpLeg', 'LeftLeg', 'LeftFoot', 'LeftToe', 'RightUpLeg', 'RightLeg', 'RightFoot', 'RightToe', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head',
         'LeftShoulder', 'LeftArm', 'LeftForeArm', 'LeftHand', 'RightShoulder', 'RightArm', 'RightForeArm', 'RightHand']
ABOVE = [-1, 0, 1, 2, 3, 0, 5, 6, 7, 0, 9, 10, 11, 12, 11, 14, 15, 16, 11, 18, 19, 20]
N = {n: i for i, n in enumerate(NAMES)}
SAME = [N[b.replace('ToeBase', 'Toe')] for b in BONES]
ARM = [B[s + b] for s in ('Left', 'Right') for b in ('Arm', 'ForeArm', 'Hand')]
TORSO = [i for i in range(14) if i not in ARM]

def read(z, name):
    """World matrices and joints in metres, Y up, of a BVH file."""
    t = z.read(f'lafan/{name}.bvh').decode(); k = t.index('MOTION'); head = t[:k]
    assert re.findall(r'(?:ROOT|JOINT) (\w+)', head) == NAMES
    off = np.array([[float(x) for x in m.split()] for m in re.findall(r'OFFSET ([^\n]+)\n\s*CHANNELS', head)]) / 100
    lines = t[k:].split('\n', 3); d = np.array(lines[3].split(), float).reshape(int(lines[1].split()[1]), 69)
    w = R.from_euler('XYZ', d[:, 3:].reshape(-1, 3), degrees=True).as_matrix().reshape(-1, 22, 3, 3); p = np.zeros((len(d), 22, 3)); p[:, 0] = d[:, :3] / 100
    for i in range(1, 22): w[:, i] = w[:, ABOVE[i]] @ w[:, i]; p[:, i] = p[:, ABOVE[i]] + w[:, ABOVE[i]] @ off[i]
    return w, p

def calm(a, hz=5.):
    """Without the jitter of the cameras."""
    return sosfiltfilt(butter(2, hz / (FPS / 2), output='sos'), a, axis=0, padlen=min(20, len(a) - 1))

def turned(w, p):
    """The same with the person facing -Z, the right hand towards +X, and the middle of the ankles at the origin."""
    r = (p[:, N['RightUpLeg']] - p[:, N['LeftUpLeg']] + .5 * (p[:, N['RightArm']] - p[:, N['LeftArm']])).mean(0); r[1] = 0; r /= np.linalg.norm(r)
    m = np.stack([r, [0, 1, 0], np.cross(r, [0, 1, 0])]); w, p = m @ w, p @ m.T
    w = calm(w); u, _, v = np.linalg.svd(w); w = u @ v; p = calm(p)
    return w, p - np.median(p[:, [N['LeftFoot'], N['RightFoot']]].mean(1), 0) * [1, 0, 1]

def mean(w): u, _, v = np.linalg.svd(w.mean(0)); return u @ v
def arc(a, b):
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b); return R.align_vectors([b, np.cross(a, b) + 1e-9], [a, np.cross(a, b) + 1e-9])[0].as_matrix() if np.linalg.norm(np.cross(a, b)) > 1e-6 else np.eye(3)
def quiet(w, p):
    """Frames in which a person stands with both hands down."""
    return (p[:, N['LeftHand'], 1] < p[:, 0, 1] + .03) & (p[:, N['RightHand'], 1] < p[:, 0, 1] + .03)

class Study:
    """What a limb of the recorded skeleton is to one of ours, found from everybody who stands with their hands down."""
    def __init__(s, z, ids):
        s.z, s.own, arms, s.leg = z, {}, [], {}
        for k in ids:
            w, p = turned(*read(z, f'idle/idle_{k:02}')); q = quiet(w, p)
            if q.sum() < 60: q[:] = True
            # Posture is measured from how this person stands on average, all but a third of it.
            s.own[k] = mean(w[q]); s.leg[k] = float(np.median(p[:, 0, 1]))
            if q.sum() > 300: arms.append(s.own[k])
        s.arms = mean(np.array(arms)); print('arms from', len(arms), 'people')
    def bring(s, k, w, p, heads, stand):
        """Recorded matrices as quaternions of our bones in the world. `stand`: ours at ease."""
        out = np.zeros((len(w), len(BONES), 3, 3)); out[:] = np.eye(3)
        for i in TORSO: out[:, i] = w[:, SAME[i]] @ s.own[k][SAME[i]].T
        for i in ARM:
            there = s.arms[SAME[i]]; kid = i + 1 if 'Hand' not in BONES[i] else i; base = i if kid != i else i - 1
            way = stand[base] @ (heads[base + 1] - heads[base]); like = s.arms[SAME[i]] @ [1, 0, 0]
            out[:, i] = w[:, SAME[i]] @ there.T @ arc(way, like) @ stand[i]
        # Hanging arms hang as ours do, with a quarter of this person's habit: half of the people were filmed with their hands in front.
        for side in ('Left', 'Right'):
            low = p[:, N[side + 'Hand'], 1] - p[:, 0, 1]; r = np.clip((.16 - low) / .14, 0, 1); r = calm((.75 * r * r * (3 - 2 * r))[:, None], 3)[:, 0].clip(0, .75); rest = low < .04
            if rest.sum() < 8: continue
            for i in (B[side + b] for b in ('Arm', 'ForeArm', 'Hand')):
                hang = w[:, SAME[i]] @ mean(w[rest, SAME[i]]).T @ stand[i]; away = R.from_matrix(hang @ out[:, i].transpose(0, 2, 1)).as_rotvec()
                out[:, i] = R.from_rotvec(away * r[:, None]).as_matrix() @ out[:, i]
        touch(out, w, p, heads)
        q = R.from_matrix(out.reshape(-1, 3, 3)).as_quat().reshape(len(w), len(BONES), 4)
        size = (heads[0][1] + .898) / s.leg[k]
        return q, p[:, 0] * [size, 0, size]

def joints(w, heads, hips=None):
    p = np.zeros((len(w), len(BONES), 3)); p[:, 0] = heads[0] + (0 if hips is None else hips)
    for i in range(1, len(BONES)): p[:, i] = p[:, PARENT[i]] + w[:, PARENT[i]] @ (heads[i] - heads[PARENT[i]])
    return p

def touch(out, w, p, heads):
    """A hand near the face, or near the other arm, is as near to ours: the arm is bent to reach there."""
    for s, o in (('Left', 'Right'), ('Right', 'Left')):
        at = joints(out, heads); a, e, h = (B[s + b] for b in ('Arm', 'ForeArm', 'Hand')); hand = p[:, N[s + 'Hand']]
        face = p[:, N['Head']] + np.einsum('nij,j->ni', out[:, B['Head']], [0, .08, -.06]); near = hand - face; d = np.linalg.norm(near, axis=1)
        k = np.clip((.42 - d) / .17, 0, 1); k = calm((k * k * (3 - 2 * k))[:, None], 4)[:, 0].clip(0, 1)
        to = at[:, B['Head']] + np.einsum('nij,j->ni', out[:, B['Head']], [0, .08, -.06]) + near
        x = p[:, N[o + 'ForeArm']] + .55 * (p[:, N[o + 'Hand']] - p[:, N[o + 'ForeArm']]); dx = np.linalg.norm(hand - x, axis=1); kx = np.clip((.24 - dx) / .12, 0, 1) * (dx < np.linalg.norm(p[:, N[s + 'Arm']] - hand, axis=1)); kx = calm((kx * (1 - k))[:, None], 4)[:, 0].clip(0, 1)
        y = at[:, B[o + 'ForeArm']] + .55 * (at[:, B[o + 'Hand']] - at[:, B[o + 'ForeArm']]) + hand - x
        goal = at[:, h] + k[:, None] * (to - at[:, h]) + kx[:, None] * (y - at[:, h])
        for f in np.flatnonzero(k + kx > .01):
            A, E, H, G = at[f, a], at[f, e], at[f, h], goal[f]; l1, l2 = np.linalg.norm(E - A), np.linalg.norm(H - E); v = G - A; L = np.clip(np.linalg.norm(v), abs(l1 - l2) + .02, (l1 + l2) * .995); v /= np.linalg.norm(v)
            pole = E - A - v * ((E - A) @ v); pole = pole / max(np.linalg.norm(pole), 1e-6); c = (l1 * l1 + L * L - l2 * l2) / (2 * l1 * L); E2 = A + v * l1 * c + pole * l1 * np.sqrt(max(1 - c * c, 0)); H2 = A + v * L
            out[f, a] = arc(E - A, E2 - A) @ out[f, a]; out[f, e] = arc(H - E, H2 - E2) @ out[f, e]
    return out

def skeleton(sex):
    d = gzip.decompress((OUT / f'rig_{sex}.bin.gz').read_bytes()); n = struct.unpack_from('<I', d)[0]; head = json.loads(d[4:4 + n]); body = d[4 + n:]
    at, count, kind, cols = next(c for c in head['clips'] if c['name'] == 'idle')['rot']
    b = np.frombuffer(body, 'u1', count * cols * 2, at).reshape(2, cols, count).astype(np.int64); z = b[0] | b[1] << 8; v = np.cumsum((z >> 1) ^ -(z & 1), 1).T; q = ((v + 32768) % 65536 - 32768)[0].reshape(-1, 4) / 32767
    w = [None] * len(BONES); m = R.from_quat(q).as_matrix()
    for i in range(len(BONES)): w[i] = m[i] if PARENT[i] < 0 else w[PARENT[i]] @ m[i]
    return np.array(head['joints']).reshape(-1, 3), np.array(w)

def pack(q, hips, seconds):
    count = max(2, round(seconds * KEEP) + 1); l = resample(local(q), count, True); l[:, B['LeftUpLeg']:] = [0, 0, 0, 1]
    return l, resample(hips, count)

def main(path):
    z = zipfile.ZipFile(path); study = Study(z, [int(n[-6:-4]) for n in z.namelist() if re.fullmatch(r'lafan/idle/idle_\d\d\.bvh', n)])
    for sex in 'fm':
        heads, stand = skeleton(sex); k = Pack(clips=[])
        def put(name, q, hips, seconds):
            l, h = pack(q, hips, seconds); k.head['clips'].append(dict(name=name, time=seconds, speed=0, rot=k.add(np.round(l * 32767).astype('<i2').reshape(len(l), -1)), hips=k.floats(h)))
        for who, at, seconds in LIFE:
            w, p = read(z, f'idle/idle_{who:02}'); w, p = w[at:at + seconds * FPS + 1], p[at:at + seconds * FPS + 1]; w, p = turned(w, p); q, hips = study.bring(who, w, p, heads, stand); hips -= np.median(hips, 0) * [.5, 0, 1]; put('life', q, hips, seconds)
        for name, rec in ACTS:
            w, p = turned(*read(z, f'actions/{rec}')); who = int(rec.rsplit('_', 1)[1]); q, hips = study.bring(who, w, p, heads, stand); hips -= np.median(hips, 0); put(name, q, hips, (len(q) - 1) / FPS)
        k.write(f'idle_{sex}')

if __name__ == '__main__': main(sys.argv[1])
