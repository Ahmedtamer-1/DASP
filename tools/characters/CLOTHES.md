# Clothes of the character creator

`play/web/clothes_f.bin`, `clothes_m.bin`, and the pictures in `play/web/tex` hold everything the creator's characters can wear. The pages load smaller copies from `play/web/pack`, one file per garment, which `scripts/pack.py` makes.

## Where they come from

| Garment | Source |
| --- | --- |
| Baggy, straight, and slim jeans; wide-leg and suit trousers; track pants | MakeHuman `male_casualsuit02`, `male_casualsuit01`, `female_casualsuit01`, `male_elegantsuit01`, `female_sportsuit01` |
| T-shirt, long sleeve, shirt, striped shirt, field jacket, suit | MakeHuman `male_casualsuit06`, `02`, `01`, `03`, `05`, `male_elegantsuit01` |
| Leather shoes | MakeHuman `shoes01` |
| Oversized and cropped tee, wide-leg cut | Recut from the garments above |
| Cargos, joggers, shorts, skirts, hoodie, tank, tights, sneakers, boots | Made here, in `scripts/styles.py` and `scripts/wardrobe.py` |
| Hair | Strands grown in `scripts/hair.py` and `scripts/pack.py`. The MakeHuman hair (`long01`, `ponytail01`, and `hair_bun_brown` by RehmanPolanski) is still in the files but no longer used |

The MakeHuman models were released under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) in September 2020 by Data Collection AB, Joel Palmius, and Jonas Hauquier. The community asset packs are CC0 1.0 as well. Attribution is not required; it is given here so that the origin stays known. The files were taken from the npm package [`ara3d-data`](https://www.npmjs.com/package/ara3d-data) 1.4.0, which is CC0-1.0 and repeats these terms in `assets/LICENSE.txt`.

## Regenerate

Needs Python with numpy, scipy, scikit-image, pymeshlab, and Pillow, plus Node and Blood 0.0.28. Run from the project root:

```sh
npm pack ara3d-data@1.4.0 && tar xf ara3d-data-1.4.0.tgz
export ARA3D_DATA=$PWD/package/assets
python3 tools/characters/scripts/styles.py textures
python3 tools/characters/scripts/styles.py
python3 tools/characters/scripts/pack.py
./play/web/build.sh
node play/web/bake_clothes.cjs
python3 tools/characters/scripts/pack.py clothes
./play/web/build.sh
node play/web/verify_creator.cjs
node play/web/verify_fabric.cjs
```

`styles.py` fits every garment to both bodies. `bake_clothes.cjs` then lets the cloth simulation hang each one on the standing body for eight seconds and stores where it came to rest, so characters load already dressed. The same simulation keeps running in the creator and the game.

## Fabrics

`MADE_OF` in `play/web/look.js` says what each garment is sewn from. `WEAVE` in `play/web/person.js` draws the fabric, and `feel` and `poise` in `play/src/look.blood` give its weight, stretch, stiffness, and how firmly it holds its cut. `verify_fabric.cjs` runs in the same trousers sewn from every fabric and checks that denim swings and folds less than crepe.

Shirts, jackets, and the suit follow the body without simulation, because their collars and layers are modelled.
