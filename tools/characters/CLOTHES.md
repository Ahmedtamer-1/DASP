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

## Studded jacket, gambeson, silver, and the rest of the dark wardrobe

These models are by the artists below, from Sketchfab, and were taken from the Objaverse collection. Each is licensed under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). All of them were fitted to the bodies here, and their pictures were changed as noted.

| In the creator | Model | By | Changes |
| --- | --- | --- | --- |
| Studded jacket | [Rock Jacket (mid-poly)](https://sketchfab.com/3d-models/rock-jacket-mid-poly-25711a832a344c2dbe0b592c9d98707b) | Teliri | Dyed black. The marks of bands were taken off and replaced by drawings of our own |
| Gambeson | [Gambeson](https://sketchfab.com/3d-models/gambeson-0fc44d2876ed449ca9473e78c83a8d39) | Leon Steiner | Dyed charcoal and wine |
| Corset | [Medieval Corset 001](https://sketchfab.com/3d-models/medieval-corset-001-7c8c94ed8c324cb6a7dfe6ce9fc084ca) | MarbleBallStudio | Blue brocade dyed plum |
| Plaid and chain | [Plaid Gothic Mini Skirt](https://sketchfab.com/3d-models/plaid-gothic-mini-skirt-7a1869479e58422b84ad18533b5b4439) | Yasmany Batista | Belt flattened |
| Leather pants | [Leather Pants (Free)](https://sketchfab.com/3d-models/leather-pants-free-f3d8e925db784591ad54ce18a27e540d) | wolfgar74 | Dyed black |
| Knee boots | [Leather Boots](https://sketchfab.com/3d-models/leather-boots-01e35903910841fdb2f3c4dc41ff8b74) | Flenehens | Mirrored to make a pair |
| Studded collar | [Studded Punk Collar](https://sketchfab.com/3d-models/studded-punk-collar-a4cb561a34f8467096b4f8cadbb00ebb) | SpaceCat | Bent around the neck |
| Cross chain | [Cross Chain 2](https://sketchfab.com/3d-models/cross-chain-2-c286785e30bd44d8b179d28ad100b065) | Tiko | Recolored |
| Skull | [Skull Ring](https://sketchfab.com/3d-models/skull-ring-cbf799fad63e40d48cca3c9d5c67d337) | Binhou | Recolored |
| Celtic seal | [Celtic silver ring](https://sketchfab.com/3d-models/celtic-silver-ring-652808223e544ea2a014fd77cf99efb2) | Aren Boada | Recolored |

The thorned veil was made here. `tools/veil` describes it and models it with parts of [Bloodshot](https://github.com/anomalyco/bloodshot), which is under the MIT license (`tools/veil/BLOODSHOT-LICENSE.txt`). Nothing of Bloodshot is in the program.

`tools/bake_wardrobe.py PACK_DIR MODELS_DIR` fits all of it and writes the pictures.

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

`underarm.py` has already opened the underarms of the packed hoodies, where `styles.py` had closed the gap between sleeve and body. Run it again after `pack.py` packs them anew.

`styles.py` fits every garment to both bodies. `bake_clothes.cjs` then lets the cloth simulation hang each one on the standing body for eight seconds and stores where it came to rest, so characters load already dressed. The same simulation keeps running in the creator and the game.

## Fabrics

`MADE_OF` in `play/web/look.js` says what each garment is sewn from. `WEAVE` in `play/web/person.js` draws the fabric, and `feel` and `poise` in `play/src/look.blood` give its weight, stretch, stiffness, and how firmly it holds its cut. `verify_fabric.cjs` runs in the same trousers sewn from every fabric and checks that denim swings and folds less than crepe.

Shirts, jackets, and the suit follow the body without simulation, because their collars and layers are modelled.
