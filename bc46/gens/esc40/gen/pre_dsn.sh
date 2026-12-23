#!/bin/zsh
# Generation 7 (g13): route each ESC power stage before the DSN (tools/esc_template.py), then extract again so
# route_in.json and the later steps see that copper.
cd "$(dirname "$0")/.."
PY=~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
export KICAD_FPLIB=~/Applications/KiCad.app/Contents/SharedSupport/footprints
$PY ../../tools/esc_template.py . || exit 1
$PY gen/pcb_build.py extract cad BC46
