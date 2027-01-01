#!/usr/bin/env python3
"""Compiles the shaders of the app into `app/data/shaders`, where the program finds them.

    python3 app/build.py

Needs glslangValidator."""
import pathlib, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent


def shader(job):
    path, rays, out = job
    cmd = ['glslangValidator', '--target-env', 'vulkan1.3', '-V', '-gVS', '-g0', '--quiet', *(['-DRAYS=1'] if rays else []), f'-I{HERE / "shaders"}', path, '-o', out]
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    return r.returncode == 0 or print(path.name, r.stdout)


def shaders():
    out = HERE / 'data/shaders'
    out.mkdir(parents=True, exist_ok=True)
    newest = max(p.stat().st_mtime for p in (HERE / 'shaders').glob('*.glsl'))
    jobs = []
    for p in sorted((HERE / 'shaders').iterdir()):
        if p.suffix == '.glsl':
            continue
        # Programs that trace rays come in a second version, for cards that can.
        for rays in [False, True] if '#ifdef RAYS' in p.read_text() else [False]:
            to = out / f'{p.name}{".rays" if rays else ""}.spv'
            if not to.exists() or to.stat().st_mtime < max(newest, p.stat().st_mtime):
                jobs.append((p, rays, to))
    with ThreadPoolExecutor() as pool:
        if not all(list(pool.map(shader, jobs))):
            sys.exit('a shader did not compile')


if __name__ == '__main__':
    shaders()
