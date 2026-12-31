#!/bin/sh
# Builds the browser playground into play/web/dist. Serve that folder over HTTP to play.
set -eu
cd "$(dirname "$0")/../.."
mkdir -p play/web/dist
blood build dasp_play --target wasm32-unknown-unknown --emit cdylib -o play/web/dist/play.wasm
cp play/web/person.js play/web/look.js play/web/creator.html play/web/index.html play/web/fabric.html play/web/wardrobe.html play/web/dist/
cp play/web/f.bin play/web/m.bin play/web/wardrobe.bin play/web/dist/
rm -rf play/web/dist/tex play/web/dist/pack play/web/dist/clothes_*.bin play/web/dist/rig_*.bin
cp -r play/web/tex play/web/pack play/web/dist/ && rm -f play/web/dist/tex/hair_*
