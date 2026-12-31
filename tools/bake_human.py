#!/usr/bin/env python3
"""Work in progress: builds adult body shapes from MakeHuman's CC0 assets as a NumPy archive.

Usage: bake_human.py MAKEHUMAN_CHECKOUT MPFB2_CHECKOUT OUT.npz
Only assets marked CC0 are read (base mesh, targets, rig, weights). Every shape is an adult.
"""
import os, sys
import numpy as np

MH, MPFB, OUT = sys.argv[1:4]
DATA = os.path.join(MH, 'makehuman/data')
SEXES = ('female', 'male')

def load_obj(path):
    v, vt, faces, group = [], [], [], ''
    for line in open(path):
        p = line.split()
        if not p: continue
        if p[0] == 'v': v.append([float(x) for x in p[1:4]])
        elif p[0] == 'vt': vt.append([float(x) for x in p[1:3]])
        elif p[0] == 'g': group = p[1]
        elif p[0] == 'f':
            c = [tuple(int(x or 0) - 1 for x in q.split('/')[:2]) for q in p[1:]]
            faces.append((group, c))
    return np.array(v), np.array(vt), faces

V, VT, FACES = load_obj(os.path.join(DATA, '3dobjs/base.obj'))

def target(rel):
    d = np.zeros_like(V); path = os.path.join(DATA, 'targets', rel + '.target')
    for line in open(path):
        if line[0] == '#' or not line.strip(): continue
        i, x, y, z = line.split(); d[int(i)] = (float(x), float(y), float(z))
    return d

def shape(sex, muscle, weight, ideal=1.0, height=0.0, cup=0.0):
    """Adult body. `muscle` and `weight` run -1..1 around average."""
    d = np.zeros_like(V)
    for race, part in RACES[sex].items(): d += part * target(f'macrodetails/{race}-{sex}-young')
    def split(x, name): return [(('max' if x > 0 else 'min') + name, abs(x)), ('average' + name, 1 - abs(x))]
    for m, a in split(muscle, 'muscle'):
        for w, b in split(weight, 'weight'):
            k = a * b
            if k == 0: continue
            d += k * target(f'macrodetails/universal-{sex}-young-{m}-{w}')
            if ideal: d += k * ideal * target(f'macrodetails/proportions/{sex}-young-{m}-{w}-idealproportions')
            if height: d += k * abs(height) * target(f"macrodetails/height/{sex}-young-{m}-{w}-{'max' if height > 0 else 'min'}height")
    for rel, k in EXTRA[sex].items(): d += k * target(rel)
    return V + d

RACES = {'female': {'caucasian': .5, 'african': .2, 'asian': .3}, 'male': {'caucasian': .6, 'african': .25, 'asian': .15}}
EXTRA = {'female': {'hip/hip-waist-up': .15}, 'male': {}}

BODY = [[i for i, _ in c] for g, c in FACES if g == 'body']
EDGES = np.unique(np.sort(np.array([(f[k], f[k - 1]) for f in BODY for k in range(4)]), axis=1), axis=0)

def garment(sex):
    """How far inside the underwear each vertex sits, 0..1, measured on the unshaped base mesh."""
    x, y = np.abs(V[:, 0]), V[:, 1]
    def ramp(d): return np.clip(d / .25 + .5, 0, 1)
    low = -.62 + .75 * np.maximum(x - .35, 0) if sex == 'female' else -1.5
    g = ramp(1.55 - y) * ramp(y - low) * (x < 2.4)
    if sex == 'female':
        g = np.maximum(g, ramp(y - 2.55) * ramp(4.75 - y) * (x < 2.0))
    return g

def dress(p, sex):
    """Lets the covered surface hang like cloth: detail under it is bridged, then lifted off the skin."""
    g = garment(sex)[:, None]; n = np.bincount(EDGES.ravel(), minlength=len(p))[:, None].clip(1); p = p.copy()
    for _ in range(26):
        near = np.zeros_like(p); np.add.at(near, EDGES[:, 0], p[EDGES[:, 1]]); np.add.at(near, EDGES[:, 1], p[EDGES[:, 0]])
        near /= n; out = near - p
        p += g * .55 * out
    q = np.array(BODY); f = np.cross(p[q[:, 2]] - p[q[:, 0]], p[q[:, 3]] - p[q[:, 1]]); m = np.zeros_like(p)
    for k in range(4): np.add.at(m, q[:, k], f)
    m /= np.linalg.norm(m, axis=1, keepdims=True).clip(1e-9)
    return p + m * g * .045
if __name__ == '__main__':
    np.savez(OUT, female=dress(shape('female', .45, -.12), 'female'), male=dress(shape('male', .75, -.1), 'male'))
