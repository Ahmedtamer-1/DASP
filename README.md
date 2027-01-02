<div align="center">

# DASP

**Pure-Blood 3D Game Engine — Zero FFI, PBR, Soft Shadows, Reflections, Bloom, Studio HUD & Multi-Format Export**

[The app](#the-app) · [Features](#features) · [Gallery](#gallery) · [Architecture](#architecture) · [Quickstart](#quickstart) · [CLI & Exports](#cli-flags) · [Roadmap](#roadmap)

<br>

![DASP Golden-Hour PBR Hero Render](docs/assets/hero.png)

</div>

DASP is a general-purpose 3D game engine written in [Blood](https://github.com/anomalyco/blood) (`v0.0.28`). Its core engine package (`dasp`) has `caps: []` and zero FFI — covering an ECS scene graph, procedural geometry + Wavefront `.obj` loading, fixed-timestep physics, atmospheric sky/IBL lighting, 3×3 PCF soft shadows, analytic scene/mirror reflections, separable HDR bloom, an in-engine Studio HUD, a multi-format asset/HTML5 export suite, and a `gpu.Gpu` render-pass backend.

---

## The app

![The character creator](docs/assets/app_creator.jpg)

`app/` is the character creator and the game as one native program, written in Blood, for Windows and Linux, drawn with Vulkan. It has three kinds of light, fast, ray traced, and path traced, and needs no browser.

```sh
python3 app/build.py && app/out/dasp
python3 app/build.py --windows --package   # out/DASP-windows/DASP.exe
```

<table>
  <tr>
    <td align="center" width="36%"><img src="docs/assets/app_outfit.gif" alt="A character in a studded jacket, plaid skirt, and knee boots, turning around" width="100%"><br><sub>Studded jacket, plaid and chain, knee boots</sub></td>
    <td align="center" width="64%"><img src="docs/assets/app_sliders.gif" alt="The weight and muscle sliders changing a body, with the clothes following" width="100%"><br><sub>Body sliders, with the clothes and jewelry following</sub></td>
  </tr>
</table>

### Clothes and silver

![Four outfits: studded jacket with plaid skirt, gambeson, corset with leather pants, and studded jacket with leather pants](docs/assets/app_outfits.jpg)

![Close-ups: thorned veil, back of the jacket, collar and cross chain, plaid](docs/assets/app_details.jpg)

A studded jacket, corset, gambeson, plaid skirt with a chain, leather pants, and knee boots, in their own colors and metal. The Jewelry page has a studded collar, a cross chain, two rings, and a veil that covers the eyes. Everything fits both bodies and every slider.

### Hair, skin, and light

![Five hairstyles: bob, curly, long, ponytail, and bun](docs/assets/app_hair.jpg)

<table>
  <tr>
    <td align="center" width="46%"><img src="docs/assets/app_path.jpg" alt="The studded jacket and thorned veil in path traced light" width="100%"><br><sub>Path traced</sub></td>
    <td align="center" width="54%"><img src="docs/assets/app_skin.jpg" alt="Skin with pores, freckles, and fine hairs" width="100%"><br><sub>Pores, relief, freckles, and fine hairs</sub></td>
  </tr>
</table>

### In the course

![A character in a gambeson running and jumping through the course](docs/assets/app_course.gif)

Body and face have sliders, every garment comes off and combines with any other, and a plain base layer always stays. The new clothes and jewelry, except the veil, are adapted from models by Teliri, Leon Steiner, MarbleBallStudio, Yasmany Batista, wolfgar74, Flenehens, SpaceCat, Tiko, Binhou, and Aren Boada, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); links and changes are in [`CLOTHES.md`](tools/characters/CLOTHES.md). More in [`app/README.md`](app/README.md).

---

## Gallery

### Live Motion & Render Pipeline

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/assets/turntable.gif" alt="DASP 3D Turntable & Physics Simulation" width="100%">
      <br><sub><b>Turntable &amp; Physics Simulation</b> — Blood CPU PBR render of bouncing metallic sphere, hierarchical spinning cube, glowing cyan crystal, sky dome, soft shadows &amp; mirror pool reflections.</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/assets/render_modes.gif" alt="DASP Render Modes Cycle" width="100%">
      <br><sub><b>Render Modes Cycle</b> — Cycling <code>Lit PBR</code>, <code>Reflections</code>, <code>Shadows</code>, <code>Normals</code>, <code>Depth</code>, and <code>Albedo</code> with the live in-engine Studio HUD.</sub>
    </td>
  </tr>
</table>

### Studio HUD & Debug Render Passes

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/assets/studio_hud.png" alt="DASP Studio HUD with Telemetry and Shadow Map PiP" width="100%">
      <br><sub><b>Studio HUD Overlay</b> — Real-time 5×7 bitmap telemetry, <code>SHD</code>/<code>RFL</code>/<code>BLM</code> pass pills, coverage bar &amp; live Shadow Map depth PiP.</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/assets/render_passes.png" alt="DASP 2x2 Render Passes Grid" width="100%">
      <br><sub><b>Render Passes Grid</b> — <code>Reflections</code> (top-left), <code>Shadows</code> (top-right), <code>Normals</code> (bottom-left), and <code>Depth</code> (bottom-right).</sub>
    </td>
  </tr>
</table>

---

## Playground

![DASP playground: a caped runner heading for simulated curtains and flags](docs/assets/playground.jpg)

`play/` is a small parkour course that uses every movement ability. The whole game, together with the fabric lab below, is a **360 KB WebAssembly file, 148 KB gzipped**, with no host imports. The page around it is one hand-written HTML file with a WebGL2 renderer.

```sh
python3 play/web/start.py            # the game
python3 play/web/start.py creator    # the character creator
python3 play/web/start.py wardrobe   # or fabric
```

This builds what is missing (with [Blood](#quickstart)), serves it on this computer, and opens the browser. To do it by hand, run `./play/web/build.sh` and serve `play/web/dist` over HTTP.

| Input | Action |
| --- | --- |
| `WASD` / left stick / touch drag | Move |
| Mouse / right stick / touch drag | Look |
| `Space` | Jump, climb ledges |
| `Shift` | Sprint |
| `C` or `Ctrl` | Slide, crouch |
| `R` | Restart |
| `V` | Change character |
| `L` | Lens flare on or off |

### Character creator in the browser

![Eight characters made in the creator, from baggy jeans to a suit](docs/assets/creator_cast.jpg)

<table>
  <tr>
    <td align="center" width="36%"><img src="docs/assets/creator.gif" alt="Characters walking in baggy jeans, cargos, a midi skirt, and a suit" width="100%"><br><sub>Simulated clothes while walking</sub></td>
    <td align="center" width="64%"><img src="docs/assets/creator_game.gif" alt="A created character running, sliding, and climbing stairs in baggy jeans" width="100%"><br><sub>The same character in the game</sub></td>
  </tr>
</table>

This is the older, lighter version of the app's creator. Open it from the game's menu or with `python3 play/web/start.py creator`. Pick a body, skin tone, height, and hair, then dress the character:

| | Styles |
| --- | --- |
| Bottoms | Baggy, straight, or slim jeans, cargos, wide leg, suit trousers, joggers, track pants, shorts, skirt, midi skirt |
| Tops | T-shirt, oversized tee, long sleeve, hoodie, shirt, striped shirt, field jacket, suit and tie, cropped tee, tank |
| Details | Prints, tucked in or out, ripped knees, sheer or opaque tights, sneakers, boots, leather shoes, barefoot |
| Hair | Bob, curly, long, ponytail, bun, shaved |
| Face | Eye color, freckles, moles, blush, scars, brows, stubble, lips |

Every color can be changed. **Save** keeps a character in this browser, **Copy link** shares it, and **Play as this character** takes it into the game, where slides and hard landings rip the trousers and `R` mends them.

![The creator page](docs/assets/creator.jpg)

Trousers, skirts, tees, and hoodies are simulated by `dasp.cloth`. Each was hung on the body once until it settled, and that shape is stored, so characters appear already dressed. Each fabric has its own weight, stiffness, and weave: denim moves as one heavy piece, crepe flutters. Hair is drawn as strands. Most garments are MakeHuman models released under CC0; [`CLOTHES.md`](tools/characters/CLOTHES.md) lists all sources and how to rebuild them, and [`MOTION.md`](tools/characters/MOTION.md) does the same for the movement. `node play/web/verify_creator.cjs` wears every garment on both bodies while standing, running, dashing, falling, and ripped.

### Fabric lab

![Fabric lab: a ball pressing through sheer black nylon while ink and gel run down it](docs/assets/fabric.jpg)

`play/web/fabric.html` is built alongside the playground and shares its WebAssembly file. A 65x65 knit sheet is stretched in a frame while a ball, bar, or cube presses into it. Pull it, snag it to start runs, pour six liquids over it, swap between nylon, fishnet, lace, and cable knit, and mend it. All physics runs on the CPU in Blood; the knit itself is drawn by the page's shader.

### Wardrobe

![Wardrobe: fishnet tights while walking, and torn nylon](docs/assets/wardrobe.jpg)

`play/web/wardrobe.html` dresses the female character in simulated tights and a skirt. Pull or snag either one: threads snap, runs climb the leg, and Mend closes them. As in real knit, a run drops the stitches of its columns but keeps their cross threads, which stay stretched over the skin. Tights come in nylon or fishnet from 10 to 80 denier. Her tank top and underwear are fixed. The panty and foot of the tights and the skirt's waistband are reinforced and do not tear.

The garments are cut from the body in `play/web/f.bin` by [`wardrobe.py`](tools/characters/scripts/wardrobe.py); rerun it after rebaking her. `node play/web/verify_wardrobe.cjs` runs them through the built WebAssembly file: standing, walking, tearing, and mending.

She wears the same outfit in the playground. There the skirt catches the wind as she runs, sliding scrapes holes in the tights, and a hard landing splits a knee. Runs then travel from the damage, and `R` starts over in whole tights. Tights are simulated only once they are torn. `node play/web/verify_outfit.cjs` checks it all at running and falling speeds, and in a strong wind.

---

## Features

- **Weighted movement (`dasp.loco`)** — A kinematic capsule with run, sprint, slide, variable-height jump, ledge climb, stair stepping, slope limits, coyote time, jump buffering, and moving-platform carry. It reports events and a pose (heading, lean, squash, crouch, stride) for a character model to follow, and AI can drive the same code.
- **Real cloth (`dasp.cloth`)** — XPBD simulation of any triangle mesh: stretch, bend, tethers, wind with gusts, friction against every collider, self-collision, and pins that follow entities. Used for capes, flags, and curtains.
- **Tearing and runs:** `ClothConfig.knit(denier)` gives stretchy fabric from sheer to dense. Threads snap under strain, runs travel along the knit, `grab` pulls a soft tent, and `mend` restores everything at once.
- **Garments:** `Cloth.step_worn` rests cloth on a moving `Skin`, with `tighten` for hosiery tension, `reinforce` for hems and waistbands, `mend_onto` to lead torn cloth back around a limb, and `place` to put on a drape recorded earlier.
- **Surface liquids (`dasp.fluid`):** a conservative height-field solver on the fabric's UV square. Drops bead, cling, run, soak in, stain, and drain through holes.
- **Secondary motion (`dasp.sway`):** `Strand` for hair, tails, and straps; `Bob` for ears, pouches, and charms.
- **Stable rigid bodies (`dasp.phys`)** — Sequential impulses with warm starting, box SAT manifolds, friction, rolling, tumbling, and stacks that come to rest.
- **Chase camera (`dasp.cam`)** — Spring follow with look-ahead, speed field of view, landing dip, and wall avoidance.
- **Atmospheric Sky & IBL (`dasp.light`)** — Rayleigh/Mie horizon-to-zenith sky dome, procedural Perlin fBm clouds, HDR sun disc, and roughness-aware diffuse/specular IBL (`golden_hour`, `daylight`, `studio_night`).
- **Soft Shadows & Scene Reflections (`dasp.light`, `dasp.raster`)** — Orthographic directional shadow map with 3×3 PCF soft filtering, analytic proxy reflection tracing (`Sphere`, `Box`, `Plane`), and clearcoat/mirror `reflectivity`.
- **Linear HDR PBR Rasterizer (`dasp.raster`)** — Cook-Torrance GGX metallic-roughness shading, procedural micro-bump normals, ground-contact AO, near-plane Sutherland-Hodgman clipping, perspective-correct interpolation, half-res separable Gaussian bloom, radial vignette, ACES filmic tonemapping, 6 debug modes, and 24-bit ANSI preview.
- **In-Engine Studio HUD (`dasp.gui`)** — Porter-Duff alpha blending, shapes, progress bars, built-in 5×7 bitmap font, bordered shadow/depth PiP viewer, and `draw_studio_hud`.
- **ECS, Geometry, Camera & Physics** — Generational entity IDs with cycle-checked hierarchy, primitives + fBm terrain + Wavefront `.obj` parser, RH `[0, 1]` camera/frustum culling/ray picking, and `FixedStep` sphere/box/capsule/plane rigid-body physics.
- **GPU Render-Pass Backend (`dasp.gpu_pass`)** — Upgraded `WGSL_PBR_SHADER` (GGX, Schlick Fresnel, sky IBL, fog, ACES), little-endian vertex/index/256B uniform packing, and zero-leak linear typestate submission over `gpu.Gpu`.
- **Multi-Format Export Suite (`dasp.export`)** — PNG, JPEG, BMP, GIF, PPM, world `.obj` + `.mtl`, JSON scene round-trip (`std.Json`), `.wgsl` shader export, and a self-contained HTML5/WebGL2 Studio viewer.

---

## Architecture

| File | Namespace | Responsibility |
| --- | --- | --- |
| [`dasp/src/types.blood`](dasp/src/types.blood) | `dasp` | Handles, `Transform3D`, 32-byte `Vertex`, `Mesh`, `Material` (`reflectivity`, `bump_strength`), `Texture2D`, lights, physics & input types |
| [`dasp/src/ecs.blood`](dasp/src/ecs.blood) | `dasp.ecs` | Generational `World`, slot reuse, cycle-checked parent/child scene graph, transforms, asset registries, world AABBs |
| [`dasp/src/geometry.blood`](dasp/src/geometry.blood) | `dasp.geom` | `cube`, `plane`, `uv_sphere`, `cylinder`, Perlin fBm `terrain`, normals, transforms, mesh merge, Wavefront `.obj` parser |
| [`dasp/src/camera.blood`](dasp/src/camera.blood) | `dasp.cam` | Perspective/orthographic `Camera` (RH `+Y` up, `[0, 1]` depth), Gribb-Hartmann `Frustum`, `screen_ray`, `OrbitController`, `FpsController`, `ChaseCamera` |
| [`dasp/src/lighting.blood`](dasp/src/lighting.blood) | `dasp.light` | `SkyConfig`, IBL diffuse/specular, `ReflectionScene` analytic ray-trace proxies, `ShadowMap` + 3×3 PCF |
| [`dasp/src/raster.blood`](dasp/src/raster.blood) | `dasp.raster` | Linear HDR `Framebuffer`, sky dome, `shade_pbr_env`, `draw_mesh_lit`, half-res bloom, vignette, ACES, 6 `RenderMode`s, ANSI preview |
| [`dasp/src/gui.blood`](dasp/src/gui.blood) | `dasp.gui` | Alpha-blended primitives, 5×7 bitmap font, progress bars, `draw_depth_pip`, `draw_studio_hud` |
| [`dasp/src/gpu_backend.blood`](dasp/src/gpu_backend.blood) | `dasp.gpu_pass` | `WGSL_PBR_SHADER`, 32B vertex / 256B uniform packing, batched linear `gpu.Gpu` render pass |
| [`dasp/src/physics.blood`](dasp/src/physics.blood) | `dasp.phys` | `FixedStep` accumulator, warm-started impulse solver, sphere/box/capsule/plane contacts, `apply_impulse`, `raycast_world` |
| [`dasp/src/collide.blood`](dasp/src/collide.blood) | `dasp.col` | Collider snapshots, signed distances, capsule and sphere sweeps shared by movement, cloth, and camera |
| [`dasp/src/locomotion.blood`](dasp/src/locomotion.blood) | `dasp.loco` | `Mover`, `MoveConfig` tuning, `MoveEvents`, `MovePose` |
| [`dasp/src/cloth.blood`](dasp/src/cloth.blood) | `dasp.cloth` | XPBD `Cloth` from any mesh, `ClothConfig` tuning, pins and attachments |
| [`dasp/src/fluid.blood`](dasp/src/fluid.blood) | `dasp.fluid` | `Film` liquid solver and six `Liquid` presets |
| [`dasp/src/sway.blood`](dasp/src/sway.blood) | `dasp.sway` | `Strand` chains and `Bob` soft attachments |
| [`dasp/src/loop.blood`](dasp/src/loop.blood) | `dasp.engine` | Swappable `Input` service, `Engine` stepping, `spawn_character`, `dress_character`, `add_cloth`, shadow/reflection scene building, frustum-culled HDR rendering, `render_with_hud`, `submit_gpu` |
| [`dasp/src/export.blood`](dasp/src/export.blood) | `dasp.export` | PNG, JPEG, BMP, GIF, PPM, world `.obj` + `.mtl`, JSON scene round-trip, `.wgsl`, self-contained HTML5/WebGL2 Studio export |
| [`demo/src/main.blood`](demo/src/main.blood) | `dasp_demo` | Golden-hour showcase scene, CLI flags, frame-sequence capture, and full 9-file export run |
| [`play/src/lab.blood`](play/src/lab.blood) | `dasp_play` | Fabric lab: frame, pressing forms, tools |
| [`play/src/wardrobe.blood`](play/src/wardrobe.blood) | `dasp_play` | Tights and skirt worn by a walking character |
| [`play/src/look.blood`](play/src/look.blood) | `dasp_play` | Everyday clothes of created characters |
| [`play/src/course.blood`](play/src/course.blood) | `dasp_play` | Playground course, orbs, checkpoints, frame blending |
| [`play/src/web.blood`](play/src/web.blood) | `dasp_play` | WebAssembly exports used by [`play/web/index.html`](play/web/index.html) |

### Dependencies

- **`dasp`** (`caps: []`, zero FFI): `math`, `color`, `image`, `gpu`, `noise`
- **`dasp_demo`** (`caps: [.Fs, .Stdio, .Clock, .Env]`): `dasp`, `math`, `color`, `image`, `gpu`

---

## Quickstart

Requires [Blood](https://github.com/anomalyco/blood) `0.0.28` (`curl -fsSL https://blood-lang.org/install.sh | sh`).

```sh
blood check
blood test
blood lint
blood build dasp_demo.main -o dasp_demo
./dasp_demo
```

The workspace currently passes **283/283** unit and integration tests. Build the app once before testing it, so that its shaders exist.

---

## CLI Flags

```sh
./dasp_demo --width 640 --height 360 --mode lit --out out
```

| Flag | Default | Description |
| --- | --- | --- |
| `--width N`, `--height N` | `640`, `360` | Output render resolution (`1..=4096`) |
| `--mode MODE` | `lit` | Render pass: `lit`, `albedo`, `normals`, `depth`, `shadows`, `reflections` |
| `--no-shadows` | off | Disable directional shadow map & PCF sampling |
| `--no-reflections` | off | Disable scene reflection proxy tracing |
| `--no-bloom` | off | Disable separable HDR bloom |
| `--no-sky` | off | Disable procedural atmospheric sky dome |
| `--hud` | off | Overlay the Studio HUD onto `dasp_frame.png` as well as `dasp_hud.png` |
| `--out DIR` | `out` | Output directory for exported files |
| `--frames N` | `52` | Number of simulation frames to step (`1..=600`) |
| `--sequence DIR` | *(none)* | Capture PNG frame sequence (`frame_000.png`, ...) during simulation |
| `--seq-stride N` | `3` | Save one sequence frame every `N` simulation steps |

### Exported Artifacts (`out/`)

| File | Description |
| --- | --- |
| `dasp_frame.png` / `dasp_frame.jpg` / `dasp_frame.bmp` | Hero PBR render (plus `export_gif` & `export_ppm` in `dasp.export`) |
| `dasp_hud.png` | Render with Studio HUD telemetry overlay and Shadow Map PiP |
| `dasp_scene.obj` / `dasp_scene.mtl` | World-space scene geometry and PBR material definitions |
| `dasp_scene.json` | Serialized scene graph, camera, lights, and entity metadata |
| `dasp_pbr.wgsl` | Upgraded PBR + IBL + Fresnel + fog + ACES WGSL shader |
| `dasp_studio.html` | Self-contained interactive WebGL2 Studio viewer & one-click exporter |

---

## Roadmap

- **Native windowing & live input:** Wire `dasp.engine.Input` and a hardware swapchain to Blood's `pkg/ui` (`wgpu-native` + Vulkan on Linux, Metal on macOS, D3D12 on Windows).
- **Audio:** Integrate Blood's `audio` / `audio.sfx` packages for collision impacts and ambient sound driven by `dasp.phys.Contact`.
- **Character:** Rigged model driven by `MovePose`, replacing the playground's stand-in capsule.
- **Gameplay systems:** Add AI states, and level loading from `dasp.export.import_scene_json`.
- **Animation & particles:** Drive skeletal/node hierarchies and billboard particle bursts using Blood's `motion` package.
- **Hardware shadow & reflection passes:** Bind `dasp_pbr.wgsl` into a native `gpu.Gpu` backend with depth attachment and planar reflection targets.
