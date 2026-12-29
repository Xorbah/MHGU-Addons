#!/usr/bin/env bash
# Inspect a built package without executing or loading its Windows DLL.
set -euo pipefail
cd "$(dirname "$0")/.."
export LC_ALL=C
fail() { printf '%s\n' "$*" >&2; exit 1; }
module=PartyModules/CircularHUD
dll="$module/CircularHUD.dll"
[[ -s "$dll" ]] || fail "Missing $dll. Run bash build.sh first."
[[ $(tr -d '\r' < PartyModules/enabled.txt) == CircularHUD ]] || fail 'Unexpected module list'
info=$("${MINGW_OBJDUMP:-x86_64-w64-mingw32-objdump}" -p "$dll")
grep -q 'file format pei-x86-64' <<<"$info" || fail 'Expected a Windows x64 module'
grep -Eq '^[[:space:]]+DLL[[:space:]]*$' <<<"$info" || fail 'Expected a DLL'
for symbol in mhgu_engine_module_api mhgu_engine_module_entry; do
    grep -Eq "^[[:space:]]*\[.*\][[:space:]].*[[:space:]]$symbol$|^[[:space:]]*\[.*\][[:space:]]+$symbol$" <<<"$info" || fail "Missing export $symbol"
done
check_shader() {
    local path="$module/$1" size
    [[ -s "$path" ]] || fail "Missing or empty shader: $path"
    size=$(wc -c < "$path")
    (( size < $2 )) || fail "Shader exceeds its source buffer: $path"
    [[ $(tr -d '\000' < "$path" | wc -c) -eq $size ]] || fail "Embedded NUL in $path"
    grep -q '^#version ' "$path" || fail "Missing shader version in $path"
}
check_shader circular.vert 8192
check_shader circular.frag 24576
check_shader textures.comp 8192
echo 'Circular HUD module, exports and shader files passed.'

tmp=$(mktemp -d)
trap 'rm -f -- "$tmp/nameplate"; rmdir -- "$tmp"' EXIT
"${CC:-cc}" -std=c11 -Wall -Wextra -Werror tests/nameplate.c -lm -o "$tmp/nameplate"
"$tmp/nameplate"
echo 'Hunter nameplate layout checks passed.'
