#!/bin/sh
# Builds the browser playground into play/web/dist. Serve that folder over HTTP to play.
set -eu
cd "$(dirname "$0")/../.."
mkdir -p play/web/dist
blood build dasp_play --target wasm32-unknown-unknown --emit cdylib -o play/web/dist/play.wasm
cp play/web/look.js play/web/creator.html play/web/index.html play/web/fabric.html play/web/wardrobe.html play/web/dist/
cp play/web/f.bin play/web/m.bin play/web/wardrobe.bin play/web/clothes_f.bin play/web/clothes_m.bin play/web/rig_f.bin play/web/rig_m.bin play/web/dist/
rm -rf play/web/dist/tex && cp -r play/web/tex play/web/dist/tex
