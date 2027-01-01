#!/usr/bin/env python3
"""Builds the simulation as machine code, and then the program around it.

    python3 native/build.py             for this computer (Linux)
    python3 native/build.py --windows   for Windows, from Linux, with MinGW
    python3 native/build.py --package   also puts program and files together in out/

Needs: blood, cargo, glslangValidator; libasound2-dev and libudev-dev on Linux; mingw-w64 and the Rust target
x86_64-pc-windows-gnu for Windows."""
import argparse, os, pathlib, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
MINGW = pathlib.Path('/usr/x86_64-w64-mingw32/lib')
SYSTEM = 'kernel32 user32 advapi32 ws2_32 bcrypt ntdll shell32 ole32 synchronization dbghelp userenv psapi'.split()


def run(*cmd, **kw):
    print('+', *cmd)
    subprocess.run([str(c) for c in cmd], check=True, cwd=ROOT, **kw)


def library(windows):
    out = HERE / 'lib' / ('windows' if windows else 'linux')
    out.mkdir(parents=True, exist_ok=True)
    sources = [*(ROOT / 'dasp/src').rglob('*.blood'), *(ROOT / 'play/src').glob('*.blood'), HERE / 'windows/crt.c']
    target = out / ('play.dll' if windows else 'libplay.a')
    if target.exists() and target.stat().st_mtime > max(s.stat().st_mtime for s in sources):
        return
    if not windows:
        return run('blood', 'build', 'play', '--release', '--emit', 'staticlib', '-o', target)
    with tempfile.TemporaryDirectory() as d:  # Blood links with the names of Microsoft's libraries. These are MinGW's.
        d = pathlib.Path(d)
        for name in ('ucrt', 'msvcrt'):
            shutil.copy(MINGW / 'libucrt.a', d / f'{name}.lib')
        for name in ('legacy_stdio_definitions', 'oldnames', 'libcmt'):
            (d / f'{name}.lib').write_bytes(b'!<arch>\n')
        for name in SYSTEM:
            shutil.copy(MINGW / f'lib{name}.a', d / f'{name}.lib')
        run('x86_64-w64-mingw32-gcc', '-O2', '-c', HERE / 'windows/crt.c', '-o', d / 'crt.o')
        run('x86_64-w64-mingw32-ar', 'rcs', d / 'vcruntime.lib', d / 'crt.o')
        run('blood', 'build', 'play', '--release', '--emit', 'cdylib', '--target', 'windows-x64', '-o', target, env={**os.environ, 'LIB': str(d)})


def package(windows):
    out = ROOT / 'out' / ('DASP-windows' if windows else 'DASP-linux')
    if out.exists():
        shutil.rmtree(out)
    for part in ('pack', 'tex'):
        shutil.copytree(ROOT / 'play/web' / part, out / 'assets' / part)
    if windows:
        shutil.copy(HERE / 'target/x86_64-pc-windows-gnu/release/dasp.exe', out / 'DASP.exe')
        shutil.copy(HERE / 'lib/windows/play.dll', out)
    else:
        shutil.copy(HERE / 'target/release/dasp', out / 'dasp')
    (out / 'credits').mkdir()
    for f in ('README.md', 'CLOTHES.md', 'MOTION.md'):  # Where everything came from, and under which licence.
        shutil.copy(ROOT / 'tools/characters' / f, out / 'credits' / f)
    shutil.copy(HERE / 'assets/Inter-LICENSE.txt', out / 'credits')
    shutil.make_archive(str(out), 'zip' if windows else 'gztar', out.parent, out.name)
    print('packed', out)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--windows', action='store_true')
    p.add_argument('--package', action='store_true')
    a = p.parse_args()
    library(a.windows)
    extra = ['--target', 'x86_64-pc-windows-gnu'] if a.windows else []
    run('cargo', 'build', '--release', '--manifest-path', HERE / 'Cargo.toml', *extra)
    if a.package:
        package(a.windows)
