# Clothes of the character creator

`play/web/clothes_f.bin`, `clothes_m.bin`, and the pictures in `play/web/tex` hold everything the creator's characters can wear.

## Where they come from

| Garment | Source |
| --- | --- |
| Baggy, straight, and slim jeans; wide-leg and suit trousers; track pants | MakeHuman `male_casualsuit02`, `male_casualsuit01`, `female_casualsuit01`, `male_elegantsuit01`, `female_sportsuit01` |
| T-shirt, long sleeve, shirt, striped shirt, field jacket, suit | MakeHuman `male_casualsuit06`, `02`, `01`, `03`, `05`, `male_elegantsuit01` |
| Leather shoes | MakeHuman `shoes01` |
| Long hair, ponytail | MakeHuman `long01`, `ponytail01` |
| Bun | MakeHuman community, `hair_bun_brown` by RehmanPolanski |
| Oversized and cropped tee, wide-leg cut | Recut from the garments above |
| Cargos, joggers, shorts, skirts, hoodie, tank, tights, sneakers, boots | Made here, in `scripts/styles.py` and `scripts/wardrobe.py` |
| Bob, curls | The characters' own strand hair, in `f.bin` and `m.bin` |

The MakeHuman models were released under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) in September 2020 by Data Collection AB, Joel Palmius, and Jonas Hauquier. The community asset packs are CC0 1.0 as well. Attribution is not required; it is given here so that the origin stays known. The files were taken from the npm package [`ara3d-data`](https://www.npmjs.com/package/ara3d-data) 1.4.0, which is CC0-1.0 and repeats these terms in `assets/LICENSE.txt`.

## Regenerate

Needs Python with numpy, scipy, scikit-image, pymeshlab, and Pillow, plus Node and Blood 0.0.28. Run from the project root:

```sh
npm pack ara3d-data@1.4.0 && tar xf ara3d-data-1.4.0.tgz
export ARA3D_DATA=$PWD/package/assets
python3 tools/characters/scripts/styles.py textures
python3 tools/characters/scripts/styles.py
./play/web/build.sh
node play/web/bake_clothes.cjs
./play/web/build.sh
node play/web/verify_creator.cjs
```

`styles.py` fits every garment to both bodies. `bake_clothes.cjs` then lets the cloth simulation hang each one on the standing body for eight seconds and stores where it came to rest, so characters load already dressed. The same simulation keeps running in the creator and the game.

Shirts, jackets, and the suit follow the body without simulation, because their collars and layers are modelled.
