# DASP, the app in Blood

The character creator and parkour course as one program, written in Blood. The picture is drawn with Vulkan 1.3; the movement, skeleton, cloth, and course are the same Blood code (`dasp` and `play`) as everywhere else in this repository, built into the one program.

Started without options it opens its window, with the character creator and the course. It can also draw pictures and films from the command line.

## Build

```sh
python3 app/build.py                       # Linux: app/out/dasp
python3 app/build.py --package             # also out/DASP-linux.tar.gz
python3 app/build.py --windows --package   # on Linux, for Windows: app/out/DASP.exe and out/DASP-windows.zip
```

Needs `blood` and `glslangValidator`; the Vulkan loader (`libvulkan.so.1`, no `-dev` package) on Linux; `mingw-w64` for Windows. The program needs a graphics card with Vulkan 1.3. Ray and path tracing also need ray query; without it the fast light is used instead.

The program reads the folder `assets` beside itself, from wherever it is started, or else the one `DASP_ASSETS` names. A build puts links to the repository's files there; a package holds copies of them and of the credits.

## Run

```sh
app/out/dasp                               # the creator and the course, in a window
app/out/dasp --shot out.png --preset 2 --view face --light path --samples 64
app/out/dasp --film out.raw --keys "0:w 90:wa 150:x" --frames 300 --size 640x360
app/out/dasp --thumbs thumbs.png
```

In the course: W A S D or the left stick moves, Space jumps or climbs, Shift sprints, V changes between walk and jog, X moves the camera to the other shoulder, the wheel zooms, Ctrl crouches or slides, R starts over, holding T lets time run, L switches the lens flare, F2 keeps a picture, F11 fills the screen, and Esc pauses. The cathedral stands east of where you start, with its town around it. A day takes 16 minutes: the sun and the full moon cross the sky, lamps and candles are lit at dusk, the bells ring the hours, and the people open the market, go to prayers, and go home.

In the creator: drag to turn, the wheel for nearer and farther, Ctrl+Z and Ctrl+Y, and H hides the panels.

Saved characters, settings and pictures are kept in `%APPDATA%\DASP` on Windows and `~/.local/share/dasp` on Linux; `DASP_HOME` names another folder. `DASP_RAYS=off` makes the window behave as on a card without ray tracing.

| Option | Meaning | If left out |
| --- | --- | --- |
| `--preset N` | Which of the ready characters | 0 |
| `--json '{..}'` | Changes to it, as the character is saved | |
| `--size WxH` | Size of the picture | 1280x900 |
| `--light fast\|rays\|path` | Soft shadow maps, traced shadows and reflections, or light followed through several bounces | fast |
| `--rays off` | Behave like a card without ray tracing | |

For `--shot`:

| Option | Meaning | If left out |
| --- | --- | --- |
| `--view NAME` | `full`, `face`, `eye`, `upper`, `hips`, `legs`, or `feet` | full |
| `--height`, `--dist`, `--yaw`, `--pitch` | Where the camera looks and from where | from the view |
| `--place N` | Which studio | 0 |
| `--samples N` | Frames that are drawn into one picture | 24 |
| `--steps N`, `--speed V` | How long the character moves before, and how fast | 90, 0 |
| `--face 1=.5,9=1` | How strong each expression is, for checking | |

`--film` plays the course at 60 steps a second and writes every second frame as plain RGBA. `--keys` says which keys are held from which step on: `w a s d`, `x` to walk, `r` to sprint, `c` to crouch, `_` to jump, and `< >` to turn the view. `--frames N` is how many steps (120), `--skip N` leaves out the first ones, and `--from YAW` with `--dist` and `--height` looks from beside the character instead of from the game's camera.

`--thumbs` draws the small pictures of clothes and hair, grey with their names in the PNG.

Two more are for checks. `--script steps.txt` plays written-down clicks and keys without a window; each line is a frame and what happens, as in `30 click 100 200` or `90 shot out.png`. `hour 18.5` sets the time, `go x y z turn tilt` stands somewhere at once, and `--watch` draws every frame, to measure speed. `--window-check` opens an empty window and prints everything it is told.

## How it is made

| Files in `src` | What they do |
| --- | --- |
| `main`, `shots`, `thumbs` | Where it starts, and the commands |
| `desk`, `stage`, `creator`, `ui`, `store` | The program in its window, what happens there, the creator, the interface, and what is saved |
| `window`, `sound`, `pad` | The window, sound and controllers, each with a file for Linux (Xlib, ALSA, evdev) and one for Windows (Win32, waveOut, XInput) |
| `pack`, `library`, `reader` | The packed characters and pictures, what has been read, and reading ahead on a second thread |
| `character`, `shape`, `body`, `face`, `brows` | What a character is, its dials, the body and garments, expressions, and eyebrows |
| `hero`, `sim`, `course` | A dressed character, the link to the simulation, and the course |
| `gpu`, `vk_abi`, `memory`, `render`, `mesh` | Vulkan, and the renderer |
| `voice`, `input`, `demo` | Sounds made on the spot, what the window tells the program, and the window check |
| `gait` | Tests of how the walk looks |

The shaders are in `shaders`; `build.py` compiles them into `data/shaders`. `tools/vk_abi.py` writes `src/vk_abi.blood`. For Windows, `windows/crt.c` supplies the few startup symbols that Microsoft's runtime would, and MinGW's import libraries are used under Microsoft's names.

Skin is drawn by `shaders/skin.glsl`: a height field of pores, creases, and lines in several sizes, chosen by the part of the body, from which the normals, roughness, and small shadows follow. Fine hairs are real strands that grow wherever skin is bare. Freckles, moles, scars, redness, age, and makeup are separate layers. On top of that come three pictures of real skin, `skin_c`, `skin_h`, and `skin_r`: only how color, height, and roughness differ from place to place, so they go with every tone. `tools/bake_skin.py` makes them.

Each garment can be taken off and combined with any other. Underwear shows once they are off, and its top and bottom can be changed or left out. The glutes and the bust each have a choice of shapes, and sliders for the rest; their shapes were measured on Meta's MHR bodies by `tools/bake_form.py`. A build sets weight, muscle, and definition at once. Bones show as weight drops, and muscles as definition rises. For now the creator shows underwear only: `WARDROBE` in `creator.blood` brings the outfits back. Trousers, skirts, tees, and hoodies are simulated; the tank, shirts, jackets, and the suit move with the body.

The interface uses [Inter](https://rsms.me/inter/) (SIL Open Font License). Where bodies, clothes, hair, and movement come from is in [`tools/characters`](../tools/characters/README.md).

## Light

| | |
| --- | --- |
| Fast | Soft shadow maps, and a simple estimate of the light from all around |
| Ray traced | Shadows, reflections, and one bounce of light are traced, then smoothed over time |
| Path traced | Light is followed through up to six bounces and a little way under the skin. The picture gets cleaner for as long as nothing moves |

The creator can use all three. The course can use the first two.

## When it fails

The program with its window runs as a second process that the first one watches, so that a crash is told even when it happens in the graphics driver. On Windows a box says what happened; on every system `problem.txt`, beside the saved characters (`%APPDATA%\DASP` on Windows), says what happened, on which card and driver, what was being done, and the last lines that were printed. The character that was being edited is kept once it has been shown for two seconds, and is there again at the next start.

For checks, `DASP_TEST_FAILURE=error|trap|fault|lost` makes the window end in that way, and `DASP_SMALL_HEAP_MB=N` behaves like a card with only `N` megabytes that both sides reach.

## Checks

```sh
blood check app
blood test app
```

One test puts clothes on the card, so the tests need a Vulkan device too; one in software will do.

`gait.blood` walks and jogs both bodies in the course and holds the measurements within limits: planted feet slide less than 0.5 mm; the feet run 4 to 12 cm apart; the hips turn 6 to 10 degrees towards the leading leg and the free hip drops 2.5 to 6 degrees; chest, head and gaze stay nearly still; the chest and then the arms trail the hips; and the character keeps its place on the screen. A second test runs, strafes, backs, sprints and stops, and checks that the chest and head still face ahead.

## Speed

Measured on a machine without a graphics card, where Mesa's llvmpipe draws on four processor cores, three runs each. Times on a real card will be quite different.

| | |
| --- | --- |
| A film of 120 steps at 320x180, from start to end | 10.7 to 11.2 s |
| Reading and dressing the first character | 263 to 299 ms |

Nearly all of the film's time is the drawing, which the shaders do.
