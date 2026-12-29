"""CPU-light verification on the existing Thicket/Hazel MODs. No stage writes.

The Hike poses are estimated from adjacent recorded control positions and
the established walking camera model. These rays are geometry regressions,
not captured pixels from a running patched renderer. The independent bank
and packed MOD comparisons do not depend on that camera reconstruction.
"""
import argparse
import json

import numpy as np

from canopy_trails import file_hash
from fern_paths import archive
from field import ROOT, nearest
from cedar_views import entries, mod, MOD, origins, room, strip_faces, hits, views, project, REVIEW
from hazel_sight import patch
from cedar_trails import PINS


def _check(ok, reason):
    if not ok:
        raise AssertionError(reason)


def _front(tri, view, pix):
    return min((float(z) for z, _, front in hits(tri, views[view][0], *pix) if front),
               default=float("inf"))


def _bank_height(tri, points):
    # Cull to the footprint first, then interpolate each point independently.
    tri = tri[((tri[:, :, 0].max(1) > 27500) & (tri[:, :, 0].min(1) < 28200)
               & (tri[:, :, 2].max(1) > 2100) & (tri[:, :, 2].min(1) < 2450))]
    a, b, c = tri.transpose(1, 0, 2)
    u, v = b-a, c-a
    det = u[:, 0]*v[:, 2]-u[:, 2]*v[:, 0]
    d = points[:, None, :]-a
    with np.errstate(divide="ignore", invalid="ignore"):
        s = (d[:, :, 0]*v[:, 2]-d[:, :, 2]*v[:, 0])/det
        t = (u[:, 0]*d[:, :, 2]-u[:, 2]*d[:, :, 0])/det
        height = a[:, 1]+s*u[:, 1]+t*v[:, 1]
    live = (s >= -1.e-7) & (t >= -1.e-7) & (s+t <= 1.0000001)
    _check(live.any(axis=1).all(), "Missing bank coverage")
    return np.max(np.where(live, height, -np.inf), axis=1)


def _distance(points, edge):
    paths = json.loads((REVIEW/"Routes.json").read_bytes())["paths"]
    path, = [t for t in paths if t["areas"] == edge]
    d = nearest(points, np.asarray(path["points"]))[0]
    return float(d.min())-path["halfWidth"]


def verify(key):
    src = ROOT/("thicket-field-"+key)/archive(key)
    _check(file_hash(src) == PINS[key], "Wrong Thicket stage")
    rows = entries(src)
    day = key == "day"
    report = {"variant": key, "source": PINS[key], "edits": {}, "hike3": [], "hike4": []}
    for area in (4, 5):
        suffix = f"m01a{area:02}"+("d" if day else "n")
        raw, = [b for name, kind, b in rows if kind == MOD and name.endswith(suffix)]
        packed, stats = patch(raw, key, area)
        for invalid, label in [(packed, key), (raw, "sync" if day else "day")]:
            try:
                patch(invalid, label, area)
            except ValueError:
                pass
            else:
                raise AssertionError("Source pin did not reject wrong or repeated input")
        a, b = mod.parse(raw), mod.parse(packed)
        slot = stats["slot"]
        for ix, mesh in enumerate(a["mesh_list"]):
            old = strip_faces(a, mesh)
            new = strip_faces(b, b["mesh_list"][ix])
            if ix == slot:
                _check(np.array_equal(old[:, :, [0, 2]], new[:, :, [0, 2]]), "XZ edit")
                before, after = old+origins[area], new+origins[area]
            else:
                _check(np.array_equal(old, new), "Other draw altered")
        report["edits"][str(area)] = stats
        moved = np.any(before != after, axis=2)
        old, idx = np.unique(before[moved], axis=0, return_index=True)
        new = after[moved][idx]
        if area == 4:
            bank_model = room(rows, 1, not day)
            bank = strip_faces(bank_model, bank_model["mesh_list"][65 if day else 74])+origins[1]
            keep = old[:, 2] > 2100
            _check(keep.sum() == 9 and len(old) == 11, "Unexpected root change")
            def profile(vertices):
                v = vertices[keep]
                return np.concatenate([np.linspace(i, j, 65) for i, j in zip(v, v[1:])])
            p, q = profile(old), profile(new)
            height = _bank_height(bank, q)
            gap, embed = p[:, 1]-height, height-q[:, 1]
            edge = _distance(q, [2, 4])
            # Leave the entire standard 490-unit camera boom and at least
            # 110 more units outside the edge, even at the narrow return.
            _check(np.all(gap > 170) and np.all((embed > 25) & (embed < 75)) and edge > 600,
                   "Unseated rim or excessive coverage")
            report["bank"] = dict(samples=len(q), oldGap=[round(float(x), 2) for x in
                                   (min(gap), max(gap))], newDepth=[round(float(x), 2)
                                   for x in (min(embed), max(embed))], trailMargin=round(edge, 2))
            for view, body, foot, control in [(0, (523, 160), (521, 180), (378, 112)),
                                              (1, (459, 160), (455, 186), (367, 147))]:
                _check(all(2100 < _front(m, view, body) < 2500 for m in (before, after)),
                       "Trunk no longer visible")
                hit = _front(after, view, foot)
                _check(2100 < hit < 2500 < _front(bank, view, foot) < _front(before, view, foot),
                       "Gap ray still exposed")
                _check(all(_front(m, view, control) > _front(bank, view, control) for m in (before, after)),
                       "Adjacent wall occluded")
                report["hike3"].append(dict(view=view, foot=foot, newDepth=hit,
                                            oldBankDepth=_front(bank, view, foot)))
        else:
            _check(len(old) == 2 and min(old[:, 1]) > 2500 and (new[:, 1] > old[:, 1]).all(),
                   "Unexpected canopy change")
            canopy = strip_faces(a, a["mesh_list"][17 if day else 56])+origins[5]
            _check(_distance(new, [4, 5]) > 300, "Tab near deck")
            for view, tab in [(2, (222, 7)), (3, (220, 7))]:
                _check(_front(before, view, tab) < 9000 < _front(after, view, tab),
                       "Tab ray not cleared")
                top = float(project(after[[4, 5]], views[view][0])[:, :, 1].max())
                _check(top < -4 and _front(canopy, view, (308, 12)) < 9000,
                       "Upper tab still exposed or unrelated canopy changed")
                def widths(tri):
                    return [sum(_front(tri, view, (x, y)) < 9000 for x in range(210, 232))
                            for y in (0, 4, 8, 12)]
                initial, final = widths(before), widths(after)
                _check(min(initial) >= 7 and max(final) <= 1, "Residual wide tab")
                report["hike4"].append(dict(view=view, tab=tab, bottomY=round(top, 2),
                                            oldWidths=initial, newWidths=final))
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("variant", choices=[*PINS, "all"], nargs="?", default="all")
    args = cli.parse_args()
    for variant in PINS if args.variant == "all" else [args.variant]:
        print(json.dumps(verify(variant), allow_nan=False), flush=True)
