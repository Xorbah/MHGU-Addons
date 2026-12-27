"""Exercise the actual release and damage code across the Greatbow catalog.

Run with Python 3 and a native C compiler in the project's WSL environment.
This checks pre-critical raw power only. It does not simulate a hunt.
"""
from pathlib import Path
import argparse
import ctypes as C
import json
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


class Release(C.Structure):
    _fields_ = [('motion', C.c_uint), ('recovery', C.c_uint), ('distill', C.c_uint)]


def catalog():
    text = (ROOT / 'module/greatbow_native.c').read_text(encoding='utf-8')
    bows = re.findall(r'^\s*\{"([^"]+)","[^"]+",(\d+),', text, re.M)
    ranks = re.findall(r'^\s*\{(\d+),\d+\}, /\* (.*?) \*/', text, re.M)
    assert len(bows) == 55 and len(ranks) == 56
    for index, (name, raw) in enumerate(bows, 1):
        yield index, 1, name, int(raw)
    by_name = {name: i for i, (name, _) in enumerate(bows, 1)}
    for raw, label in ranks:
        name, _, level = label.partition(' Lv ')
        yield by_name[name], int(level or 2), name, int(raw)


def check(lib):
    lib.gb_timed_release.argtypes = [C.c_uint] * 3 + [C.c_int] * 4
    lib.gb_timed_release.restype = Release
    lib.gb_contact_power.argtypes = [C.c_uint, C.c_uint, C.c_int]
    lib.gb_contact_power.restype = C.c_uint
    lib.family.argtypes = [C.c_uint]
    lib.row.argtypes = [C.c_uint, C.c_uint]
    rows, ids, tests = [], set(), 0
    progression = {}
    for index, level, name, raw in catalog():
        row = lib.row(index, level)
        assert row not in ids and row > 0, (name, level, row)
        ids.add(row)
        family = lib.family(index)
        pierce = index in (11, 21, 36, 46, 49)
        for style in range(6):
            for ticks in (0, 6, 7, 11, 12, 15, 23, 24, 60, 61, 75, 89, 90):
                for queued, tired in ((0, 0), (1, 0), (0, 1)):
                    if queued and ticks:
                        continue
                    release = lib.gb_timed_release(family, style, ticks, queued,
                                                  int(style == 2), int(style == 5), tired)
                    if tired or ticks == 90:
                        assert (release.motion, release.recovery, release.distill) == (132, 32, 0)
                    if queued:
                        assert release.motion == {2: 200, 5: 180}.get(style, 165)
                    last = 0
                    for bonus in (-10, 0, 6, 10, 15, 30):
                        p = lib.gb_contact_power(family, release.motion, raw + bonus)
                        expected = ((raw + bonus) * release.motion + 50) // 100
                        if pierce:
                            expected = (expected + 1) // 3
                        assert p == expected and p > last, (name, level, style, ticks, bonus)
                        last = p
                        tests += 1
        rows.append(dict(name=name, level=level, attack=raw, row=row,
                         power=lib.gb_contact_power(family, 165, raw),
                         power_plus_15=lib.gb_contact_power(family, 165, raw + 15)))
        progression[index, level] = rows[-1]
    assert ids == set(range(1, 112))

    # The final forms have new IDs and reset to equipment level one.
    # Compare actual shot power across those transitions as well as Lv 2/3.
    edges = [((i, level - 1), (i, level)) for i, level in progression if level > 1]
    edges.extend(((i, 3), (i + 25, 1)) for i in range(1, 22))
    edges.extend(((i, level), (target, 1)) for i, level, target in
                 ((22, 1, 23), (23, 1, 24), (23, 1, 25), (24, 1, 55), (53, 3, 54)))
    assert len(edges) == len(set(dst for _, dst in edges)) == 82
    for src, dst in edges:
        lower, upper = progression[src], progression[dst]
        for field in ('attack', 'power', 'power_plus_15'):
            assert upper[field] > lower[field], (src, dst, field, lower, upper)
    return dict(checks=tests, upgrades=len(edges), styles=6, forms=55, ranks=len(rows), records=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'bindings.c'
        src.write_text('''#include "greatbow.h"
int family(unsigned id) { return gb_family(id); }
int row(unsigned id, unsigned lv) {
    unsigned n = gb_first(id) + lv - 1;
    return gb_owner(n) == id ? (int)n : -1;
}
''')
        path = Path(tmp) / 'cycle.so'
        subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                        '-I', ROOT/'module', ROOT/'module/greatbow.c', src, '-o', path], check=True)
        results = check(C.CDLL(str(path)))
    if args.report:
        args.report.write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8')
    print(f"{results['checks']} power checks across {results['ranks']} ranks and six styles passed")


if __name__ == '__main__':
    main()
