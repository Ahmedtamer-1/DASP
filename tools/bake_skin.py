#!/usr/bin/env python3
"""Takes the fine detail of the skin maps of Vitruvian for the app: freckles, pores, hairs, and how rough the skin is.

Usage: bake_skin.py TEXTURES_DIR      (needs NumPy, SciPy, and OpenCV)

TEXTURES_DIR is textures/4K of https://github.com/Upliner/CharMorph-Vitruvian (its config.yaml says CC0). Our bodies have the
topology of Vitruvian, so its maps fit them. The colors painted on the points of the body keep the broad tones, and what is
written here is only how the map differs from those, so any tone of skin can be chosen.

Writes play/web/tex/skin_c.webp (color, .5 is no change), skin_h.webp (height), skin_r.webp (roughness), each with the four
tiles of the body in two rows, and play/web/pack/skin_f and skin_m (where each point of the body lies on them).
"""
import gzip, json, os, struct, sys
from pathlib import Path
os.environ['OPENCV_IO_ENABLE_OPENEXR'] = '1'
import cv2
import numpy as np
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'tools/characters/scripts'))
import pack
SRC = Path(sys.argv[1]); SIDE = 2048; vit = np.load(ROOT / 'tools/characters/scripts/vit.npz')
F, UV, MI, TILE = vit['F'], vit['uv'].reshape(-1, 4, 2).astype(float), vit['mi'], vit['tile'].astype(int); SKIN = np.isin(MI, (4, 5))

def read(name, t, side=SIDE):
    a = cv2.imread(str(SRC / f'{name}.{1001 + t}.exr'), cv2.IMREAD_UNCHANGED).astype('f4'); a = a[..., ::-1] if a.ndim == 3 else a[..., None]
    return cv2.resize(a, (side, side), interpolation=cv2.INTER_AREA).reshape(side, side, -1)
def soft(a, s): return cv2.GaussianBlur(a, (0, 0), s).reshape(a.shape)
def atlas(tiles): return np.concatenate([np.concatenate(tiles[:2], 1), np.concatenate(tiles[2:], 1)])
def level(a): return np.clip(np.round(a * 255), 0, 255).astype('u1')

def arrays(name):
    raw = gzip.open(ROOT / f'play/web/pack/{name}.bin.gz').read(); k = struct.unpack('<I', raw[:4])[0]; head = json.loads(raw[4:4 + k]); b = raw[4 + k:]
    def ints(v):
        at, n, kind, c = v; s = int(kind[1]); a = np.frombuffer(b[at:at + n * c * s], 'u1').reshape(s, c, n).astype(np.int64)
        z = sum(a[i] << (8 * i) for i in range(s)); return (np.cumsum((z >> 1) ^ -(z & 1), 1) & ((1 << 8 * s) - 1)).T
    return head, ints

def points(sex):
    """Gives each corner its place on the map. Where two parts of the map meet, a point of the body becomes two."""
    head, ints = arrays(f'body_{sex}'); tris = ints(head['tris']).reshape(-1, 3); n = head['at']['q'][1]; where = {}
    for q in np.flatnonzero(SKIN):
        for k in range(4):
            a, b = sorted((F[q, k], F[q, (k + 1) % 4])); where.setdefault((a, b), []).append(q)
            if k < 2: a, b = sorted((F[q, k], F[q, k + 2])); where.setdefault((a, b), []).append(q)
    uv = np.full((n, 2), 65535, 'u2'); of = {}; extra = []; more = []; known = {}; out = tris.copy()
    for i, t in enumerate(tris):
        if t.max() >= head['count']: continue
        for q in where.get(tuple(sorted(t[:2])), ()):
            if t[2] in F[q]: break
        else: continue
        tile = TILE[q] - 1001
        for k in range(3):
            u = UV[q, np.flatnonzero(F[q] == t[k])[0]] % 1.; p = np.array([(tile % 2 + u[0]) / 2, (tile // 2 + 1 - u[1]) / 2]); p = tuple(np.minimum(np.round(p * 65535), 65534).astype(int)); v = int(t[k])
            if v not in of: of[v] = p; uv[v] = p; known[v, p] = v
            near = known.get((v, p))
            if near is None:
                near = n + len(extra); extra.append(v); more.append(p)
            known[v, p] = near; out[i, k] = near
    k = pack.Pack(); k.head['of'] = k.add(np.array(extra, 'u2').reshape(-1, 1)); k.head['uv'] = k.add(np.concatenate([uv, np.array(more, 'u2').reshape(-1, 2)])); k.head['tris'] = k.add(out.reshape(-1, 3).astype('u2'))
    print(sex, 'points', n, 'more', len(extra)); k.write(f'skin_{sex}')

def covered():
    """What the base layer always hides stays plain: a mask for each tile."""
    head, ints = arrays('body_f'); q = head['at']; p = ints(q['q']) / 65535 * np.array(q['span']) + np.array(q['lo']); p = p[:, :3]; masks = []
    for t in range(4):
        m = np.zeros((SIDE, SIDE), 'u1')
        for f in np.flatnonzero(SKIN & (TILE == 1001 + t)):
            c = p[F[f]].mean(0)
            if (abs(c[0]) < .15 and .29 < c[1] < .44 and c[2] < .03) or (abs(c[0]) < .05 and -.05 < c[1] < .06):
                cv2.fillConvexPoly(m, np.round(np.c_[UV[f, :, 0] % 1, 1 - UV[f, :, 1] % 1] * SIDE).astype('i4'), 255)
        masks.append(soft(cv2.dilate(m, np.ones((9, 9), 'u1')).astype('f4')[..., None] / 255, 10))
    return masks

if __name__ == '__main__':
    OUT = ROOT / 'play/web/tex'; hide = covered(); color, high, rough = [], [], []
    for t in range(4):
        # The points of the body are about 5 mm apart, 2 on the face, and keep what is broader than that.
        mm = (.196, .485, .322, .492)[t]; wide = (3.0 if t == 0 else 6.0) / mm
        a = np.maximum(read('Light_Skin_Color', t), .004); r = a / soft(a, wide); r = np.clip(r, .55, 1.6)
        color.append(.5 * (1 + (r - 1) * (1 - hide[t])))
        h = read('Skin_Height', t); h = h - soft(h, 2.2 / mm); s = .014
        high.append(.5 + np.clip(h / s * .33, -.5, .5) * (1 - hide[t]))
        g = read('Skin_Roughness', t, 512); rough.append(np.clip(.5 + (g - .40) * .8, 0, 1))
    for name, tiles, q in (('skin_c', color, 86), ('skin_h', high, 84), ('skin_r', rough, 85)):
        a = level(atlas(tiles)); a = a[..., ::-1] if a.shape[2] == 3 else np.repeat(a, 3, 2)
        cv2.imwrite(str(OUT / f'{name}.webp'), a, [cv2.IMWRITE_WEBP_QUALITY, q]); print(name, a.shape, (OUT / f'{name}.webp').stat().st_size // 1024, 'KB')
    for sex in 'fm': points(sex)
