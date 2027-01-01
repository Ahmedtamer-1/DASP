# Character upgrade — Sol handoff

The combined Sol and Astra edits are unstaged in the local working tree. See character-roadmap.md for capture and build commands.

## Implemented in this pass

- **Walk**: in dasp/src/anim.blood, a free-arm correction runs after foot IK and before hand-contact IK. It uses the actual same-side ankle displacement for opposition, targets a compact arc and 15-degree elbow bend, preserves segment lengths and existing axial twist, and filters forearm direction for wrist follow-through (24 ms time constant). It fades out for running, crouching, airborne movement, sliding, climbing and contact. The existing jog checks are retained; new bilateral walk assertions have been added, not executed.
- **Skin and clothing surface maps**: the existing generated 1024-pixel skin relief now uses finer, shallower pores, weaker ridge and groove patterns, restrained cavity tint, independently editable pigment variation and roughness, and filtered high-frequency cloth details. Fabrics retain their own weave, sheen and material response. This does not replace the vertex color with photographed or artist-baked UV maps.
- **Eyes and groom**: iris threads fade with footprint, sclera and limbal ring are less dark, pupil size is editable. Lash guides are individually drawn, more tapered and sparse below the eye, with gentle curl, no scalp-sway or scalp collision, no stray duplicates, and adjustable length and thickness. Head hair uses slightly finer strands and less frizz; strand budget and existing hairstyles remain.
- **Customization**: 15 appended dials (47 -> 62) for forehead slope, cheek fullness, jaw angle, nose bridge, nostril width, lip contour, lash length/thickness, pore size, roughness, pigment variation, pupil size, back volume, forearm and calf size. Existing saved key identities remain intact. New shape controls use the common body/clothes/head/hair warp, and face/body resets include the new geometry. JSON default and shape invalidation test source was added.
- **GPU ABI**: appended skin_controls / skinControls to the shared frame (3248 -> 3264 bytes). Treat Blood and GLSL changes as one unit.

## Astra implementation and checks

The working tree now includes three-axis pelvic response with two fixed-step substeps, a bounded displacement per side, movement reset, and different support for tight, loose and skirt styles. Both clothing collision shells receive each step's offsets. The GPU applies the interpolated field and adjusts normals for the body and rigid pieces. Simulated garments receive it through collision. This replaces the earlier full-body upload. This is a spring approximation. Support and damping still need visual calibration.

The pose header uses two previously unused floats for left and right hand relaxation. A wrist-weighted finger bend uses the current rig's wrist axis and fades under hand contact. The digits remain grouped. Camera gaze no longer drives expression weights. Facial springs use bounded substeps. Verify face stability with a camera orbit and a neutral expression.

Raster and secondary eye shading now share iris coordinates. Updated secondary skin response and added normal-based rejection to screen-space skin scattering. The final frame layout has 74 fields totaling 3296 bytes including motion and surface controls. Rebuild all shaders and Blood modules together.

Completed checks include Git whitespace, 62 distinct dial keys and matching ranges, shader includes and delimiter balance, and independent comparisons of all declared frame field names and byte offsets. A separate scalar simulation of the spring equations settled for all three support settings. These checks do not establish native compilation or visual correctness.

Blood and glslangValidator were unavailable, WSL returned E_ACCESSDENIED, and package registry DNS failed. Run the native tests and render checks in character-roadmap.md in a configured environment. Include both body rigs, hand contact, blink, camera orbit, tight and loose garments, and a sudden stop. Compare normal and ray views. Authored photographic maps, separate digit articulation and volumetric tissue simulation remain outside these edits.

## Git handoff

The local archive branch local/character-review has synthetic history; the source snapshot is upstream 8e04a55. Preserve the existing working tree and earlier commits. When the user switches back for Git, apply the reviewed changes onto a genuine origin/main-based branch using patches or a fresh clone; never push or force-push the synthetic branch. Leave the two pre-existing untracked preview PNGs out of the commit unless the user requests them.
