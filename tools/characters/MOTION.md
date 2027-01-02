# Movement of the characters

`play/web/pack/rig_f.bin.gz` and `rig_m.bin.gz` hold the skeleton, the skin weights, and the recorded clips. `scripts/motion.py` makes them and `scripts/pack.py` packs them.

## Where the clips come from

The clips are motion capture from the Carnegie Mellon University Motion Capture Database, read from the npm package [`ara3d`](https://www.npmjs.com/package/ara3d) (MIT). The database may be used freely, also in commercial products. The motion data itself may not be resold, even converted.

> The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.

### Waiting

How characters stand and wait, in `idle_f.bin.gz` and `idle_m.bin.gz`, comes from [StayStill](https://doi.org/10.5281/zenodo.18741736), recordings of people who were asked to stand still (MIT, see `STAYSTILL-LICENSE.txt`).

> Eneko Atxa Landa, Igor Rodriguez, Elena Lazkano, Taras Kucherenko: StayStill: a large-scale 3D idle animation dataset. Computer Graphics Forum, 2026 ([arXiv 2605.13693](https://arxiv.org/abs/2605.13693)).

`scripts/idle.py` turns six stretches of 15 seconds, and fifteen short gestures, into clips for our skeleton: glances, fidgeting, stretching, and a look down at the clothes. Arms at rest are pulled most of the way to how our characters let them hang, and hands that touch the face or the other arm are solved to reach it. The data set itself is not in this repository.

## How it plays

`dasp.anim` blends the clips by speed and direction. A foot that touches the ground is then held where it landed, with the leg solved to reach it and the hips lowered to fit. Leaning, landing, looking, and breathing are added on top.

A character that stands plays the recorded stretches, one fading into the next, over feet that stay planted. Now and then it makes a gesture, and it looks at what is near. Any movement ends this at once. Each character starts at another place, so two never wait alike. When it turns, the head goes first, by about 0.09 seconds and at most 0.35 radians, after measurements of people turning on the spot ([Khobkhun, Hollands and Richards, Sensors 2021, 21(8), 2827](https://doi.org/10.3390/s21082827)).

`node play/web/verify.cjs` measures how far planted feet slide.

## Why recorded clips, and not a neural model

Checked in December 2026:

| | Why not in the game |
| --- | --- |
| [MotionBricks](https://github.com/NVlabs/GR00T-WholeBodyControl/tree/main/motionbricks) (NVIDIA) | Fast and usable commercially, but needs an NVIDIA GPU with CUDA and about 2 GB of weights, and what is released drives a robot |
| [Kimodo](https://github.com/nv-tlabs/kimodo) (NVIDIA) | Makes clips from text, but not while a game runs. It could make more clips to record here; check the licence of the checkpoint |
| [ProtoMotions](https://github.com/NVlabs/ProtoMotions) (NVIDIA) | Needs a physics simulator on a GPU |
| [LAFAN1](https://github.com/ubisoft/ubisoft-laforge-animation-dataset) (Ubisoft) | The data may not be used commercially |
