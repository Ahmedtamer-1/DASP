# DASP, the native app

The character creator and the game as one program. No browser. The simulation is the same Blood code as everywhere else in this repository, compiled to machine code; the picture is drawn with Vulkan 1.3 from Rust.

## Build and run

```sh
python3 native/build.py                       # Linux: native/target/release/dasp
python3 native/build.py --package             # and a folder and archive in out/
python3 native/build.py --windows --package   # Windows, built on Linux: out/DASP-windows/DASP.exe
```

Needs `blood`, `cargo`, and `glslangValidator`; `libasound2-dev` and `libudev-dev` on Linux; `mingw-w64` and the Rust target `x86_64-pc-windows-gnu` for Windows. The program needs a graphics card with Vulkan 1.3. Ray and path tracing also need ray query (NVIDIA RTX, AMD RX 6000, Intel Arc, or newer); without it those two choices are left out and the rest works.

Characters, settings, and pictures are kept in `%APPDATA%\DASP` on Windows and `~/.local/share/dasp` on Linux. If the program cannot start, it writes the reason to `problem.txt` there.

## Light

| | |
| --- | --- |
| Fast | Soft shadow maps, and a simple estimate of the light from all around |
| Ray traced | Shadows, reflections, and one bounce of light are traced, then smoothed over time |
| Path traced | Light is followed through up to six bounces and a little way under the skin. The picture gets cleaner for as long as nothing moves |

The creator can use all three. The game can use the first two (Settings, "Ray traced light in the game"). Sharpness "Auto" lowers the resolution until the frame rate holds.

## Skin

Skin is drawn by `../app/shaders/skin.glsl`: a height field of pores, creases, and lines in several sizes, chosen by the part of the body, from which the normals, roughness, and small shadows follow. Fine hairs are real strands that grow wherever skin is bare. Freckles, moles, scars, redness, age, and makeup are separate layers.

## Clothes

Each garment can be taken off and combined with any other. A plain base layer always stays: shorts for him, a fitted tank and shorts for her. Trousers, skirts, tees, and hoodies are simulated; the tank, shirts, jackets, and the suit move with the body.

## Keys in the game

`W A S D` move, `Space` jump or climb, `Shift` sprint, `Ctrl` crouch or slide, `R` start over, `L` lens flare, `F2` picture, `Esc` pause. Gamepads work too. In the creator, `H` hides the interface.

## Checks

```sh
cd native && cargo test --release
DASP_CHECK=1 target/release/dasp                 # with Vulkan's validation layers
target/release/dasp --shot out.png --preset 2 --light path --view face --samples 64
target/release/dasp --size 760x480 --frames 30 out.png --do "5 click 49 530"
target/release/dasp --thumbs ../app/data/thumbs.png   # the small pictures in the creator; build again afterwards
```

`DASP_RAYS=off` behaves like a card without ray tracing. The interface uses [Inter](https://rsms.me/inter/) (SIL Open Font License). Where bodies, clothes, hair, and movement come from is in [`tools/characters`](../tools/characters/README.md).
