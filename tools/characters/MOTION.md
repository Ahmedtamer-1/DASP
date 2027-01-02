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

### Steps, spine, and fingers

A foot that leaves the ground goes on with the speed it had, and one that comes down is met softly. The heel rises by rolling over the ball of the foot, and a leg is never quite straight, because the knee jumps when it is.

The chest turns against the hips, and the turn travels down the spine from the chest. How much follows measurements of 201 people walking at 5 km/h ([Huthwelker et al. 2023](https://www.unimedizin-mainz.de/fileadmin/kliniken/physik_therapie/Dokumente/Praevention/IPTPR/Huthwelker_Reference_values_gait_HMS_2023.pdf)).

The recordings have no fingers. They are moved by springs: bent at rest, closing a little as the arm swings, and a loose fist in a run. No measurements of fingers while walking were found, so this is made by eye.

### Balance and muscles

Somebody who speeds up or brakes has to lean so that the push from the ground goes through their weight. The whole body does part of that, and the trunk the rest: it leans into a start, and folds forward over hips that go back and down in a stop. It hangs on springs that are a little soft, so it lags and swings past. Checked by the tests in `app/src/gait.blood`:

- The lean grows with speed: [Thorstensson and others, Trunk movements in human locomotion, 1984](https://scilit.com/publications/93f4779da5b491214bcc0725ab32a741).
- About 33 degrees at the second step of a sprint, and 10 to 11 at full speed: [Osterwald and others, Sports 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC8538495).
- Adults stop with their weight low and behind the feet: [Cesar and Sigward 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4570872).

Ten groups of muscles on each side tighten and let go in the order that [D. Thompson's summary of the gait cycle](https://ouhsc.edu/bserdac/dthompso/web/gait/kinetics/mmactsum.htm) gives, harder with speed, in a start, and in a stop. They thicken in `app/shaders/pose.comp`. That summary is about walking; a run uses the same order within its shorter stance. The muscles do not move the bones: recordings and the balance above do that. How thick they get is chosen by eye. Loose flesh of the thighs and calves swings at 10 to 13 times a second after a step, near the [15 that were measured](https://link.springer.com/article/10.1186/s40798-022-00524-w), and less the harder the muscle works.

## Why recorded clips, and not a neural model

Checked in December 2026:

| | Why not in the game |
| --- | --- |
| [MotionBricks](https://github.com/NVlabs/GR00T-WholeBodyControl/tree/main/motionbricks) (NVIDIA) | Fast and usable commercially, but needs an NVIDIA GPU with CUDA and about 2 GB of weights, and what is released drives a robot |
| [Kimodo](https://github.com/nv-tlabs/kimodo) (NVIDIA) | Makes clips from text, but not while a game runs. It could make more clips to record here; check the licence of the checkpoint |
| [ProtoMotions](https://github.com/NVlabs/ProtoMotions) (NVIDIA) | Needs a physics simulator on a GPU |
| [LAFAN1](https://github.com/ubisoft/ubisoft-laforge-animation-dataset) (Ubisoft) | The data may not be used commercially |
