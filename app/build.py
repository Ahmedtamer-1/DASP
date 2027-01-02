#!/usr/bin/env python3
"""Compiles the shaders of the app, and builds the program around them.

    python3 app/build.py             for this computer (Linux): app/out/dasp
    python3 app/build.py --windows   for Windows, from Linux, with MinGW: app/out/DASP.exe
    python3 app/build.py --package   also puts program and files together in out/

Needs: blood and glslangValidator; the Vulkan loader (libvulkan.so.1) on Linux; mingw-w64 for Windows."""
import argparse, os, pathlib, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / 'out'
MINGW = pathlib.Path('/usr/x86_64-w64-mingw32/lib')
# System libraries the program is linked against. Those named in package.blood are added to these.
LINUX = ['vulkan']
WINDOWS = 'kernel32 user32 gdi32 winmm xinput imm32 dwmapi shcore ole32 shell32 advapi32 ws2_32 bcrypt ntdll synchronization dbghelp userenv psapi'.split()
CREDITS = ['tools/characters/README.md', 'tools/characters/CLOTHES.md', 'tools/characters/MOTION.md', 'tools/characters/SKIN_AND_SHAPE.md', 'tools/characters/MHR-LICENSE.txt', 'tools/characters/STAYSTILL-LICENSE.txt', 'app/data/fonts/Inter-LICENSE.txt']


def run(*cmd, **kw):
    print('+', *cmd, flush=True)
    subprocess.run([str(c) for c in cmd], check=True, cwd=ROOT, **kw)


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


def linked(system):
    """The libraries package.blood names for `system`."""
    found = re.search(system + r':\s*Link\s*\{[^}]*?\blibs:\s*\[([^\]]*)\]', (HERE / 'package.blood').read_text())
    return re.findall(r'"([^"]+)"', found[1]) if found else []


def linux_libraries():
    """`app/lib/linux/libNAME.so` for each library, pointing at the system's, so no -dev package is needed."""
    out = HERE / 'lib/linux'
    out.mkdir(parents=True, exist_ok=True)
    ldconfig = shutil.which('ldconfig') or '/sbin/ldconfig'
    known = subprocess.run([ldconfig, '-p'], capture_output=True, text=True, check=True).stdout
    for name in dict.fromkeys(LINUX + linked('linux')):
        found = re.search(rf'^\s*lib{re.escape(name)}\.so\.\d+ \([^)]*x86-64[^)]*\) => (\S+)$', known, re.M)
        if not found:
            if name in LINUX:
                sys.exit(f'lib{name} is not installed')
            continue  # Left to the linker, which says what is missing.
        link = out / f'lib{name}.so'
        link.unlink(missing_ok=True)
        link.symlink_to(found[1])


def windows_libraries(d):
    """Blood links with the names of Microsoft's libraries. These are MinGW's, under those names, in `d`."""
    for name in ('ucrt', 'msvcrt'):
        shutil.copy(MINGW / 'libucrt.a', d / f'{name}.lib')
    for name in ('legacy_stdio_definitions', 'oldnames', 'libcmt'):
        (d / f'{name}.lib').write_bytes(b'!<arch>\n')
    for name in dict.fromkeys(WINDOWS + linked('windows')):
        if (MINGW / f'lib{name}.a').exists():
            shutil.copy(MINGW / f'lib{name}.a', d / f'{name}.lib')
    # MinGW has nothing for Vulkan: the library is made from the names the program imports.
    names = sorted({n for p in (HERE / 'src').rglob('*.blood') for n in re.findall(r'=\s*"(vk\w+)"', p.read_text())})
    (d / 'vulkan-1.def').write_text('LIBRARY vulkan-1.dll\nEXPORTS\n' + '\n'.join(names) + '\n')
    run('x86_64-w64-mingw32-dlltool', '-d', d / 'vulkan-1.def', '-l', d / 'vulkan-1.lib')
    run('x86_64-w64-mingw32-gcc', '-O2', '-c', HERE / 'windows/crt.c', '-o', d / 'crt.o')
    run('x86_64-w64-mingw32-ar', 'rcs', d / 'vcruntime.lib', d / 'crt.o')


def development_assets():
    """`assets` beside the built program, as links, so that it starts from any folder."""
    out = OUT / 'assets'
    out.mkdir(parents=True, exist_ok=True)
    for source in [ROOT / 'play/web/pack', ROOT / 'play/web/tex', *(HERE / 'data').iterdir()]:
        link = out / source.name
        link.unlink(missing_ok=True)
        link.symlink_to(os.path.relpath(source, out))


def program(windows):
    OUT.mkdir(exist_ok=True)
    if not windows:
        linux_libraries()
        run('blood', 'build', 'app.main', '--release', '-o', OUT / 'dasp')
        return OUT / 'dasp'
    target = OUT / 'DASP.exe'
    with tempfile.TemporaryDirectory() as d:
        windows_libraries(pathlib.Path(d))
        run('blood', 'build', 'app.main', '--release', '--target', 'windows-x64', '-o', target, env={**os.environ, 'LIB': d})
    run('x86_64-w64-mingw32-objcopy', '--subsystem', 'windows', target)  # No console window behind the game.
    return target


def package(windows, built):
    out = ROOT / 'out' / ('DASP-windows' if windows else 'DASP-linux')
    if out.exists():
        shutil.rmtree(out)
    for part in ('pack', 'tex'):
        shutil.copytree(ROOT / 'play/web' / part, out / 'assets' / part)
    shutil.copytree(HERE / 'data', out / 'assets', dirs_exist_ok=True)
    shutil.copy(built, out / built.name)
    (out / 'credits').mkdir()
    for f in CREDITS:  # Where everything came from, and under which licence.
        shutil.copy(ROOT / f, out / 'credits')
    archive = shutil.make_archive(str(out), 'zip' if windows else 'gztar', out.parent, out.name)
    print('packed', archive)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--windows', action='store_true')
    p.add_argument('--package', action='store_true')
    a = p.parse_args()
    shaders()
    built = program(a.windows)
    development_assets()
    if a.package:
        package(a.windows, built)
