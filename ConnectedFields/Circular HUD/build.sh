#!/bin/bash
set -eu
cd "$(dirname "$0")"
headers=${VULKAN_HEADERS:-/usr/include}
out=${1:-PartyModules/CircularHUD/CircularHUD.dll}
mkdir -p "$(dirname "$out")"
x86_64-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Wno-cast-function-type -static -shared -s -idirafter "$headers" -Iminhook/include -o "$out" hud.c minhook/src/{hook,buffer,trampoline}.c minhook/src/hde/hde64.c -lm
