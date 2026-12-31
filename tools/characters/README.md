# DASP character study

This local snapshot uses Ahmedtamer-1/DASP branch claude/quirky-hopper-jhluhr. The source on GitHub was not modified.

## Open the characters

Open preview/f_front.blend or preview/m_front.blend in Blender 5.3.1. The scenes are posed meshes with packed skin maps and strand curves. Use the 02 | Outerwear collection for additional clothing. Each piece in 01 | Base layer can be edited separately. Bind new outfits to the same skeleton on export. The scenes contain baked poses, not live armatures. The male body coefficients from rend5.py remain unchanged. The face portraits use higher texture resolution and a portrait lens.

To try wind, use a fresh copy of a scene and open scripts/wind.py in the Blender Text Editor. Run it once, then play from frame 1. It substitutes 18,000 strands on 720 simulated guides for the full groom. The simulation is sequential, with a head collision proxy and no shoulder or clothing collisions. Reopen without saving to restore the full static groom.

## Playground

From the project root, run sh play/web/build.sh using Blood 0.0.28. Serve play/web/dist over HTTP. V switches characters. The normal capsule remains until loading succeeds. In play/web, node verify.cjs validates assets, JS and mocked draw dispatch. The WASM build and playback were checked in headless Chromium. The integration assumes the last three drawn objects are the player, visor and cape as in course.blood. Collision stays on the original capsule. The WebGL version uses vertex color, ribbon hair, spring motion and a simple gait approximation. It does not run the Blender solver or full skeletal animation.

## Regenerate

Use the original CharMorph-Vitruvian-main.zip from https://github.com/Upliner/CharMorph-Vitruvian (config.yaml specifies CC0). Extract its top folder under scripts. The morphs, weights and textures/4K directories are required. No pip packages are needed with Blender 5.3.1. Run from scripts with the Blender executable on PATH.

    blender -b --factory-startup -P studio.py -- f face 820 920 32
    blender -b --factory-startup -P studio.py -- m front 640 1140 20

Use f or m followed by face, front, side, back or q, then width, height and samples. Set SAVE=1 and BAKE=1 in the environment for front views to write the scene and binary to preview. Copy the two binaries into play/web after regeneration, then run python3 wardrobe.py (numpy, scipy) to refit the tights, skirt, and tank top. Set PO=bend with q to check bent poses separately. Garments may need adjustments after posing or large shape edits.

The scripts adapt the provided Claude handoff. W7 and M use the project mesh, new procedural face edits and raw Vitruvian skin maps. The original fitted identity basis and retouched maps were absent. Optional idb.npz and tx4 arrays may be placed beside studio.py for comparison. No reference photographs are embedded.

## Clothes

CLOTHES.md covers the clothes and hair of the character creator: sources, licences, and how to rebuild them.

## Wardrobe revision

The charcoal briefs are adapted from wolgade_female_panties_01 by Wolgade (CC0, as marked in the OBJ), distributed in the MakeHuman Community underwear01 pack at https://static.makehumancommunity.org/assets/assetpacks/underwear01.html. The OBJ and bump map are included under scripts/clothes. The material in use is created by studio.py. Its knit surface combines the asset bump with procedural fibres. The original diffuse map was not used. The matching V-neck top, straps, binding and underband are custom geometry. The woman's lashes follow front-facing intersections at the upper and lower eyelids. Hair settings are unchanged.

The rest fit was checked with Blender BVH triangle overlap on the W7 body. No intersections were found for the seven garment components. This does not guarantee animated fit. The software renderer and WebGL versions do not have identical shaders. The small game meshes carry vertex colors, without the preview's textile bump or skin maps.
