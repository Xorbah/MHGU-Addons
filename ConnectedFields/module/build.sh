#!/usr/bin/env bash
# Compile a field module from the reviewed C sources without accessing a game or a save.
set -euo pipefail
cd "$(dirname "$0")"
variant=${1:-}
variant_flags=()
case "$variant" in
  day|night) base=$variant ;;
  sync|trek) base=night; variant_flags=(-DFIELD_SYNC_TRIAL -I../Tools/Expedition) ;;
  *) echo "Usage: bash module/build.sh day|night|sync|trek" >&2; exit 2 ;;
esac
headers=${VULKAN_HEADERS:-/usr/include}
if [[ ! -f "$headers/vulkan/vulkan.h" ]]; then
  echo "Set VULKAN_HEADERS to the include directory containing vulkan/vulkan.h." >&2
  exit 1
fi
shared="../../CircularHUD"
if [[ ! -f "$shared/engine_module_api.h" ]]; then
  echo "Keep CircularHUD and ConnectedFields side by side in the same checkout." >&2
  exit 1
fi
build="../build/$variant"
module="$build/engine_modules/CircularHUD"
mkdir -p "$build/src" "$module"
# The quoted includes in hud.c select the adjacent variant's combat policy.
cp "$base/hud.c" textures.h "$shared/engine_module_api.h" "$build/src/"
if [[ "$variant" == trek ]]; then
  python3 ../Tools/Expedition/trek/prepare.py sync/combat.h "$build/src/combat.h"
else
  cp "$variant/combat.h" "$build/src/"
fi
compiler=${MINGW_CC:-x86_64-w64-mingw32-gcc}
"$compiler" "${variant_flags[@]}" -std=c11 -O2 -Wall -Wextra -Wno-cast-function-type -static -shared -s \
  -idirafter "$headers" -I"$shared/minhook/include" -o "$module/CircularHUD.dll" \
  "$build/src/hud.c" "$shared"/minhook/src/{hook,buffer,trampoline}.c \
  "$shared/minhook/src/hde/hde64.c" -lm
cp "$base/circular.frag" "$shared/PartyModules/CircularHUD/"{circular.vert,textures.comp} "$module/"
cp "$shared/PartyModules/enabled.txt" "$build/engine_modules/"
printf 'Built %s. The game-derived frontier.bin must be generated locally.\n' "$module"
