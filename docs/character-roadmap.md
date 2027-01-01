# DASP character roadmap

Phase 0 · Research and measurement | Native Blood app | Source archive [8e04a55](https://github.com/Ahmedtamer-1/DASP/commit/8e04a559c6f8242e31028100a926c5f66dcd2250)

```mermaid
flowchart TD
    A["DASP character"] --> M["Movement"]
    A --> F["Face and materials"]
    A --> E["Creator"]
    M --> W["1 · Slow walk and hands"]
    M --> P["5 · Soft tissue and clothing"]
    F --> S["2 · Skin and fabric maps"]
    F --> L["3 · Eyes and lashes"]
    E --> C["4 · Shape controls and presets"]
    S --> H["6 · Hair and performance"]
    L --> H
```

**First decision** — Use the existing slow walk as the reference speed. Keep the jog, sprint and contact animations intact. The motion brief comes from the user's description of 01:07–01:10, not a measured video. At the 60 Hz simulation rate, a delay of one to two ticks is 17–33 ms. At 30 fps, one to two video frames would mean 33–67 ms. Compare both delays before choosing.

## 0 · What we can measure now

The native creator uses 1.45 m/s for walking. The course uses its walk input. Compare both. The two 22-bone rigs end at the wrist on each side. A wrist rotation cannot bend individual fingers.

| Packed walk · elbow flexion | Left | Right |
|---|---:|---:|
| Recorded local rotation, both rigs | 7.6–44.3° | 12.3–46.2° |
| Female, approximate steady walking | 29.0–51.7° | 37.6–56.7° |
| Male, approximate steady walking | 29.3–52.1° | 37.9–57.1° |
| Both rigs, blended recording without extra flexion | 10.8–34.2° | 19.5–39.5° |
| Requested relaxed walk | 10–20° | 10–20° |

These estimates use 33 samples per rig from `play/web/pack/rig_{f,m}.bin.gz`. Normalize each local forearm quaternion. Blend from the clip mean by 0.58, then apply the walk's 0.30 radian correction and 0.028 radian relaxed arm term. Measure the angle between the upper arm and the rotated forearm using the bind joint directions. This isolates the elbow. It excludes the wrist-driven twist, interpolation between samples, breathing, collisions and transitions. The final posed angles must come from the app.

The new `app/src/gait.blood` diagnostic reports both elbows, signed outward forearm angle, wrist travel relative to the pelvis and correlation with the same-side ankle. Negative correlation indicates opposition. The existing test measures only the minimum left bend against 20–110° for both speeds. Keep it as a baseline until phase 1 replaces it with separate checks. The existing absolute correlation helper cannot distinguish synchronized from opposing motion.

## 1 · Slow walk and hands

**1A · Arms** — In `dasp/src/anim.blood`, blend in a relaxed pose only during steady, grounded walking. Use the recorded leg phase. Let the clavicle and upper arm lead the compact swing. Reduce the extra elbow flexion and correct the remaining asymmetric bend by solving for the angle in the elbow's bend plane. Preserve forearm twist. Blend out for crouching, reaching, wall contact, climbing, sliding, jumping and running. Keep hand contact IK last.

**1B · Clearance and follow-through** — Target 10–15° outward in the frontal plane, measured from down. Use the actual shaped hip, thigh and garment envelope to add only the clearance needed. Prefer the smallest shoulder adjustment, then correct the elbow plane. Keep shoulders level and palms inward. Drive a damped wrist response from the measured forearm swing. Measure both peak reversals at 60 Hz. A phase sine alone cannot guarantee this delay. [Godot two-bone IK](https://docs.godotengine.org/en/latest/classes/class_twoboneik3d.html) illustrates the pole target method in its development documentation.

**1C · Fingers** — Verify separate digit geometry and author a local relaxed-hand corrective shape with a light fingertip curl, less on the index finger. Fade it out for contacts. Add finger joints only if independent articulation is needed. A rig expansion would also change the packed bone layout and GPU frame buffers.

**Pass** — After 120 warm-up ticks, inspect 180 ticks on both bodies, then repeat with wide hips, a fitted outfit and loose layers. Report min, median and max for both elbows, signed opposition, shoulder roll, and minimum hand-to-cloth distance. Target 10–20° in steady walk, no intersections, no wrist snaps and no increase in planted foot slide. Compare rear, side and front views. Check starts, stops, jog, sprint and mantle separately.

## 2 · Face textures and materials

| Reference | Existing DASP behavior | First experiment |
|---|---|---|
| [Epic MetaHuman](https://dev.epicgames.com/documentation/metahuman/metahuman-materials-and-textures?application_version=5.9) separates baked color, surface properties, normals and scatter, with small expression-dependent changes | Vertex color and marks, generated relief tiles, procedural oil, wrinkles and fine hair | Test one authored face set on one identity. Verify UVs, seams and tangent basis before committing to a texture size. Separate color from lighting. Compare neutral and smiling expressions. |
| [Unity HDRP diffusion profiles](https://docs.unity.cn/Packages/com.unity.render-pipelines.high-definition@7.0/manual/Diffusion-Profile.html) make scattering distance, scale and thickness explicit | DASP already has two skin highlights and a Burley scattering profile with fixed RGB distances of 1.75, 0.72 and 0.42 mm | Hold exposure fixed. Compare forehead, cheek, ear and nose against calibrated region masks. Check a range of skin tones in front and back light. |
| [Godot material maps](https://docs.godotengine.org/en/4.6/tutorials/3d/standard_material_3d.html) and [roughness limiting](https://docs.godotengine.org/en/4.1/tutorials/3d/3d_antialiasing.html) | DASP stores height, slope and squared slope in relief tiles and already compensates roughness for detail | Inspect the mip chain and normal variance in motion. Preserve broad form, use detail normals for pores, and use geometry for silhouette changes. Avoid deep facial parallax. |

**2A · Diagnose** — Capture the same portrait with diffuse color, normals, roughness, thickness and scattering isolated. Inspect a Vulkan frame in [RenderDoc](https://github.com/baldurk/renderdoc). Compare fast, ray and path modes. Secondary hits in `app/shaders/light.comp` use simplified skin color and roughness. Check their contribution separately before changing lighting.

**2B · Author and filter** — Use original or properly licensed maps. Import base color as sRGB and scalar masks, normals and height as linear data. Validate the normal Y convention using a rotating light. Separate regional color variation from fine pore slope. Add makeup and expression detail as editable layers. Check 2K against 4K at the same framing, record memory and GPU time, then choose. Test a cloth swatch each for denim and jersey with distinct weave scale, roughness and edge wear.

**Pass** — No swimming pores, waxy highlights, UV seams or crushed shadow detail through a slow zoom. Keep the head shape unchanged during comparisons. Preserve the Blood runtime. Any new GPU sampling beyond the existing interface is a separate shader decision because the current Vulkan shaders are GLSL.

## 3 · Eyes and eyelashes

[Unity HDRP eyes](https://docs.unity.cn/Packages/com.unity.render-pipelines.high-definition@10.8/manual/eye-shader.html) separate iris and sclera inputs and model the cornea. DASP currently offsets a procedural iris in eye space. Test stable corneal highlights, moist lid edges and sclera shading before adding detail. Verify camera tracking with a neutral expression and frozen blink.

[MetaHuman eyelash presets](https://dev.epicgames.com/documentation/metahuman/metahuman-creator-teeth-and-eyelashes-tool-in-unreal-engine?application_version=5.9) separate styling from render representation. DASP grows 110 upper and 60 lower guides per eye when both rims are found. In `body.blood` and `face.blood`, check roots at open, half and closed lid positions. Compare sparse lower lashes, small upper clusters, tapered tips and controlled curl. Keep distribution stable when moving sliders. Test a blink and side light at portrait and gameplay distances. Reject detached roots, eyelid clipping, solid dark strips or flicker.

## 4 · Editing without damaging the face

Keep identity, expressions, gaze and grooming independent. Start with temple and crown, then add cheek volume and jaw angle. Fit brows, lids and hair roots to the edited head. Sweep minimum, neutral and maximum values and paired extremes. Check eye closure, tooth exposure, symmetry at neutral, triangle inversions, reset, undo, old character loading and JSON round trips. Preserve existing keys and defaults. Record the same camera orbit before and after each change.

## 5 · Secondary motion and cloth

`app/src/hero.blood` already drives two vertical springs from pelvic height and roll. Displacement is capped at 12 mm and any bottom scales the response to 28%. Those limits are implementation choices. Realism has not been validated. The visual update uses the body mesh while cloth follows a separate collision surface.

Measure first. Record displacement and settling after a walk, stop, turn, jump, landing and teleport. Compare motion off and on. Then test local acceleration including root movement, bounded vertical and lateral response, and material-dependent support. Reset after teleports. Couple the visible displacement to the cloth proxy and check normals. Reuse the collision and axis-limit ideas in [Godot SpringBoneSimulator3D](https://docs.godotengine.org/en/4.4/classes/class_springbonesimulator3d.html) as a reference for constraints. A bone spring alone does not simulate tissue volume.

**Pass** — No idle drift, repeated bouncing at rest, clipping through clothes or sudden shape change. Match fixed-step traces at 30, 60 and 120 Hz display rates. Profile the current full-body upload before optimizing.

## 6 · Hair and release checks

Keep the current hairstyle. Compare strand width, root shading, highlights and distance transitions under the same three lights. Check hairline fit after head edits. Budget changes against measured frame time and memory at 1080p. Prioritize visible face and hand improvements over extra strand count.

## Reproducible checkpoints

Run from the repository root with Blood 0.0.28, the project's shader tools and Vulkan. The build command uses the repository's existing Linux build script.

```sh
blood check app
blood test dasp
blood test app
python3 app/build.py
app/out/dasp --shot app/out/face.png --preset 2 --view face --light path --samples 64 --yaw 0.35
app/out/dasp --shot app/out/lids.png --preset 2 --view eye --light fast --face '0=1,1=1'
app/out/dasp --film app/out/walk.raw --keys "0:wx" --frames 300 --skip 120 --size 1280x720
```

Use identical preset, camera, lighting, exposure, seed and resolution across comparisons. The film exports every second simulation tick. Measure wrist timing in the 60 Hz test log. Save the log, stills, short clip, hardware and timings with each phase review. Keep large captures out of Git. Commit a small change with its tests, publish a review branch once verified and keep the previous accepted commit available for rollback.

**Local history** — This review started from a GitHub ZIP. The local archive commit has a different history from upstream. Transfer the changes with patches onto a branch based on fetched `origin/main`. Check for equivalent upstream changes first. Never replace remote history with the archive snapshot.
