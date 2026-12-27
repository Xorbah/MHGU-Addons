#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
headers=${VULKAN_HEADERS:-/usr/include}
if [[ ! -f "$headers/vulkan/vulkan.h" ]]; then
    echo "Set VULKAN_HEADERS to the include directory containing vulkan/vulkan.h." >&2
    exit 1
fi
out=${1:-PartyModules/CircularHUD/CircularHUD.dll}
mkdir -p "$(dirname "$out")"
"${MINGW_CC:-x86_64-w64-mingw32-gcc}" -std=c11 -O2 -Wall -Wextra -Wno-cast-function-type -static -shared -s -idirafter "$headers" -Iminhook/include -o "$out" hud.c minhook/src/{hook,buffer,trampoline}.c minhook/src/hde/hde64.c -lm
printf 'Built %s\n' "$out"
