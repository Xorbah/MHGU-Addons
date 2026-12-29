#!/bin/bash
set -eu
cd "$(dirname "$0")"
hud="../Circular HUD"
headers=${VULKAN_HEADERS:-/usr/include}
out=${1:?Pass a staging directory, optionally followed by --test}
if [[ -e "$out/enabled.txt" ]] && [[ "$(tr -d '\r' < "$out/enabled.txt")" != GreatbowFeedback ]]; then
  echo "Choose a staging directory without other modules." >&2
  exit 1
fi
# Link on the Linux filesystem. Random writes to a Windows mount can stall
# the linker, and a failed link must not leave a partial module in staging.
tmp=$(mktemp -d)
trap 'rm -f "$tmp/test_feedback.exe" "$tmp/GreatbowFeedback.dll"; rmdir "$tmp"' EXIT
trial_flags=()
if [[ ${GB_GUILD_TRIALS:-0} == 1 ]]; then trial_flags=(-DGB_GUILD_TRIALS); fi
compile() {
  x86_64-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Wno-cast-function-type -static -s \
    "${trial_flags[@]}" -idirafter "$headers" -I"$hud" -I"$hud/minhook/include" "$@" \
    "$hud"/minhook/src/{hook,buffer,trampoline}.c "$hud/minhook/src/hde/hde64.c" -lm -lwinmm -lbcrypt
}
if [[ ${2:-} == --test ]]; then
  mkdir -p "$out"
  compile -o "$tmp/test_feedback.exe" test_feedback.c
  cp "$tmp/test_feedback.exe" "$out/"
  exit 0
fi
mkdir -p "$out/GreatbowFeedback"
compile -shared -o "$tmp/GreatbowFeedback.dll" feedback.c
cp "$tmp/GreatbowFeedback.dll" "$out/GreatbowFeedback/"
cp feedback.{frag,vert} "$out/GreatbowFeedback/"
printf 'GreatbowFeedback\n' > "$out/enabled.txt"
