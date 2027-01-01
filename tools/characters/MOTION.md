# Movement of the characters

`play/web/pack/rig_f.bin.gz` and `rig_m.bin.gz` hold the skeleton, the skin weights, and the recorded clips. `scripts/motion.py` makes them and `scripts/pack.py` packs them.

## Where the clips come from

The clips are motion capture from the Carnegie Mellon University Motion Capture Database, read from the npm package [`ara3d`](https://www.npmjs.com/package/ara3d) (MIT). The database may be used freely, also in commercial products. The motion data itself may not be resold, even converted.

> The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.

## How it plays

`dasp.anim` blends the clips by speed and direction. A foot that touches the ground is then held where it landed, with the leg solved to reach it and the hips lowered to fit. Leaning, landing, looking, and breathing are added on top. `node play/web/verify.cjs` measures how far planted feet slide.

## Why recorded clips, and not a neural model

Checked in December 2026:

| | Why not in the game |
| --- | --- |
| [MotionBricks](https://github.com/NVlabs/GR00T-WholeBodyControl/tree/main/motionbricks) (NVIDIA) | Fast and usable commercially, but needs an NVIDIA GPU with CUDA and about 2 GB of weights, and what is released drives a robot |
| [Kimodo](https://github.com/nv-tlabs/kimodo) (NVIDIA) | Makes clips from text, but not while a game runs. It could make more clips to record here; check the licence of the checkpoint |
| [ProtoMotions](https://github.com/NVlabs/ProtoMotions) (NVIDIA) | Needs a physics simulator on a GPU |
| [LAFAN1](https://github.com/ubisoft/ubisoft-laforge-animation-dataset) (Ubisoft) | The data may not be used commercially |
