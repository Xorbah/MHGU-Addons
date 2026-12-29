"""Read-only Greatbow audit. Inputs are local game tables and isolated test saves."""
import argparse
import csv
import json
import re
import struct
from collections import Counter, defaultdict
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "module"
BOX = slice(0x62ee, 0x62ee + 2000 * 36)
RANKS = ("low", "high", "g")
# Earliest additional monster reward evidence. See the audit for sources.
PART_REWARDS = {735: "low", 1086: "g", 1429: "high", 1534: "high", 1535: "g",
                1650: "g", 1784: "g"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def catalog():
    source = (MODULE / "tonfa_native.c").read_text(encoding="utf8")
    names = re.findall(r'^\s*\{"([^"]+)","[^"]+",\d+,\d+,\d+,',
                       (MODULE / "greatbow_native.c").read_text(encoding="utf8"), re.M)
    require(len(set(names)) == len(names) == 55, "Expected 55 unique forms")

    def costs(table, n):
        text = source.split("static const BowCost " + table + "[] = {")[1].split("};")[0]
        rows = []
        for items, counts in re.findall(r"\{\{([\d, ]+)\},\{([\d, ]+)\}\}", text):
            ids, qty = [list(map(int, x.split(","))) for x in (items, counts)]
            require(len(ids) == len(set(ids)) == len(qty) == 3
                    and all(0 < i < 2991 for i in ids)
                    and all(0 < q <= 99 for q in qty), "Malformed cost in " + table)
            rows.append(dict(zip(ids, qty)))
        require(len(rows) == n, "Wrong number of rows in " + table)
        return rows

    base = [{318: 3, 319: 2}] + costs("bow_materials", 54)
    upgrades = costs("bow_upgrades", 56)
    parent = {i + 25: (i, 3) for i in range(1, 22)}
    parent.update({23: (22, 1), 24: (23, 1), 25: (23, 1), 54: (53, 3), 55: (24, 1)})
    result = {}
    for i, name in enumerate(names, 1):
        result[i, 1] = (name, parent.get(i), base[i - 1])
        if i <= 21 or 47 <= i <= 53:
            for level in (2, 3):
                k = (level-2)*21+i-1 if i <= 21 else 42+2*(i-47)+level-2
                result[i, level] = (name, (i, level-1), upgrades[k])
    require(len(result) == 111 and sum(not v[1] for v in result.values()) == 29, "Tree size")
    for key in result:
        seen = set()
        while key:
            require(key in result and key not in seen, "Broken upgrade path")
            seen.add(key)
            key = result[key][1]
    return result


def sources(path):
    """Positive evidence only. Gathering, stores and all unlock conditions are out of scope."""
    def records(name):
        with (path / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
            yield from csv.DictReader(f)
    evidence = defaultdict(set)
    ranks = {}
    for r in records("quest-index"):
        category, stars = r["category"], r["rank"]
        # Advanced Village quests can use a different reward tier from their stars.
        if category not in ("Hub", "Village") or not stars or r["name"].startswith("Advanced:"):
            continue
        ranks[r["quest_id"]] = ("g" if stars.startswith("G") else
                                "high" if int(stars) > (3 if category == "Hub" else 6) else "low")
    groups = defaultdict(set)
    for r in records("quest-rewards"):
        if r["quest_id"] in ranks:
            groups[r["rem"]].add(ranks[r["quest_id"]])
    for r in records("rewards"):
        if int(r["chance"]) > 0:
            evidence[int(r["item"])].update(groups[r["rem"]])
    for r in records("monster-carves"):
        if int(r["chance"]) > 0:
            evidence[int(r["item"])].add(r["rank"])
    return evidence


def read_save(path):
    b = path.read_bytes()
    require(len(b) == 5159100 and b[43] < 3 and b[40+b[43]] == 1, "Invalid active slot")
    start = 36 + struct.unpack_from("<I", b, 52+4*b[43])[0]
    require(start == 0x18cc9c + b[43]*0x11f8c4, "Unexpected slot pointer")
    slot = b[start:start+0x11f8c4]
    stacks = int.from_bytes(slot[0x278:0x278+5463], "little")
    inventory = Counter()
    for _ in range(2300):
        if stacks & 4095:
            inventory[stacks & 4095] += (stacks >> 12) & 127
        stacks >>= 19
    return (struct.unpack_from("<H", slot, 40)[0],
            struct.unpack_from("<I", slot, 0x280f)[0], inventory, slot)


def gear_jewels(slot):
    return Counter(item for row in struct.iter_unpack("<6x3H24x", slot[BOX])
                   for item in row if item)


def followups(path):
    # Quest fees are bypassed on scripted entry. The 100z refund is specific to this run.
    for case, origin, hr, delta, gains, arts in [
        ("Abandon", "LR", 1, 100, {}, None),
        ("Tour", "Mid", 5, 12, {45: 6, 56: 2, 410: 2, 259: 1, 222: 1}, None),
        ("ReloadG", "Late", 10, 0, {}, (73, 76, 79)),
        ("Arena", "ReloadG", 10, 0, {}, (73, 76, 79)),
        ("ReloadV", "Veteran", 83, 0, {}, (71, 0, 0)),
    ]:
        d = path / case
        before = d / "before/system"
        after = d / "save/save_0/system"
        require(before.read_bytes() == (path / origin / "save/save_0/system").read_bytes(),
                case + " unexpected source")
        rank0, z0, box0, s0 = read_save(before)
        rank, z, box, s = read_save(after)
        require(rank == rank0 == hr and z-z0 == delta, case + " rank or money changed")
        require(box == box0 + Counter(gains) and s[BOX] == s0[BOX], case + " inventory drift")
        if case != "ReloadV":
            require(s0 != s, case + " save was not updated")
        if arts:
            require(struct.unpack_from("<3H", s, 0x23a59) == arts, case + " Art mismatch")
        if case == "ReloadV":
            sidecar = "mhgu_de_1.bin"
            require((d / "before" / sidecar).read_bytes() ==
                    (d / "save/save_0" / sidecar).read_bytes(), "Veteran extension changed")
        yield dict(case=case, hr=rank, zenny_delta=z-z0, box_gains=gains, checked_arts=arts)


def transactions(path, tree):
    # Observed smithy totals and selected paths, independent of the C recipe data.
    scenarios = [
        ("LR", 1, 1275, [(1, 1)], [(19, 1, 1)]),
        ("Mid", 5, 5525, [(1, 1), (1, 2), (1, 3)], [(19, 1, 3)]),
        ("Late", 10, 168500, [(49, 1), (53, 1), (22, 1), (23, 1), (25, 1),
                              (53, 2), (53, 3), (54, 1)], [(19, 49, 1), (20, 54, 1), (21, 25, 1)]),
        ("Veteran", 83, 6300, [(3, 1)], []),  # linked file, verified on screen
        ("Control", 10, 91150, [(22, 1), (23, 1), (24, 1), (55, 1)], [(19, 55, 1)]),
    ]
    for case, hr, price, steps, gear in scenarios:
        d = path / case
        old_hr, z0, before, s0 = read_save(d / "before/system")
        new_hr, z, after, s = read_save(d / "save/save_0/system")
        require(new_hr == old_hr == hr, case + " unexpected rank")
        require(z0-z == price, case + " wrong price")
        need = Counter()
        for step in steps:
            need.update(tree[step][2])
        spent = before - after
        require(all(before[k]-after[k] == n for k, n in need.items()), case + " wrong materials")
        if case == "Veteran":
            require(before + gear_jewels(s0) == after + gear_jewels(s) + need,
                    "Veteran unsocketed and socketed totals differ")
            second = slice(0x18cc9c + 0x11f8c4, 0x18cc9c + 2*0x11f8c4)
            b0, b = (p.read_bytes() for p in (d / "before/system", d / "save/save_0/system"))
            require(b0[41] == b[41] == 1 and b0[second] == b[second], "Second hunter changed")
        else:
            require(spent == need, case + " unexpected material loss")
            require(after - before == Counter({2158: 2} if case in ("LR", "Mid") else {}),
                    case + " unexpected smithy output")
            require(s0[0x62ee+13*36:0x62ee+14*36] == s[0x62ee+13*36:0x62ee+14*36],
                    case + " regular Bow changed")
        for index, weapon, level in gear:
            packed, ident = struct.unpack_from("<HH", s, 0x62ee + index*36)
            require((packed & 31, ident, (packed >> 5) & 7) == (26, weapon, level-1),
                    case + " wrong saved weapon")
        yield dict(case=case, initial_hr=old_hr, saved_hr=new_hr, zenny=price, steps=steps,
                   materials=dict(need), other_decreases=dict(spent-need), increases=dict(after-before))


def verify_full_tree(path, tree):
    """Check the two saved smithy batches in the isolated v0.2.0 run."""
    source = (MODULE / "greatbow_native.c").read_text(encoding="utf8")
    costs = [0] + [int(v) for v in re.findall(
        r'^\s*\{"[^"]+","[^"]+",\d+,(\d+),', source, re.M)]
    require(len(costs) == 56, "Expected 55 base prices")
    costs[1] = 850  # inherited Petrified Bow base price
    prices = {k: costs[k[0]] * k[1] if parent else costs[k[0]] * 3 // 2
              for k, (_, parent, _) in tree.items()}

    # Two physical copies are required for the split at Razorweave.
    forged = [k for k, (_, parent, _) in tree.items() if not parent] + [(22, 1)]
    upgraded = [k for k, (_, parent, _) in tree.items() if parent] + [(23, 1)]
    leaves = [(i, 1) for i in range(26, 47)] + [(55, 1)] + [
        (i, 3) for i in range(47, 53)] + [(54, 1), (25, 1)]
    require(set(forged + upgraded) == set(tree), "Missing purchase")
    owned = Counter(forged)
    for k in upgraded:
        owned[tree[k][1]] -= 1
        owned[k] += 1
    require(+owned == Counter(leaves) and not -owned, "Inconsistent branch counts")

    def check(case, steps, expected, rank):
        folder = path / case
        old_hr, z0, inv0, old = read_save(folder / "before/system")
        hr, z, inv, slot = read_save(folder / "save/save_0/system")
        require(hr == old_hr == rank, case + " rank changed")
        need = Counter()
        for k in steps:
            need.update(tree[k][2])
        spend = sum(prices[k] for k in steps)
        extras = 0
        if case == "Restart":
            # The recorded input also forged one ordinary Petrified Blade.
            # Require its exact new row before accounting for that receipt.
            row = 0x62ee + 49 * 36
            require(old[row:row+4] == bytes(4) and
                    struct.unpack_from("<HH", slot, row) == (7, 1), "Extra receipt changed")
            extras = 1275
            need.update({318: 4, 319: 1})
        scraps = Counter({2158: 2}) if case in ("All", "Restart") else Counter()
        require(z0-z == spend+extras and inv0-inv == need and inv-inv0 == scraps,
                case + " receipt mismatch")
        require(old[0x62ee:0x62ee+19*36] == slot[0x62ee:0x62ee+19*36],
                case + " existing equipment changed")
        actual = []
        for packed, ident in struct.iter_unpack("<HH32x", slot[BOX]):
            if packed & 31 == 26:
                actual.append((ident, 1+((packed >> 5) & 7)))
        require(actual == expected, case + " unexpected Greatbow inventory")
        return dict(transactions=len(steps), greatbow_zenny=spend, other_zenny=extras,
                    balance=z, saved_greatbows=actual)

    for current, previous in (("Restart", "All"), ("Second", "Restart"), ("Third", "Arts")):
        require((path / current / "before/system").read_bytes() ==
                (path / previous / "save/save_0/system").read_bytes(), "Wrong source for " + current)
    result = dict(forge=check("All", forged, forged, 10),
                  upgrade=check("Restart", upgraded, leaves, 10),
                  high_rank=check("Mid", [(6, 1)], [(6, 1)], 5))
    require(read_save(path / "Mid/before/system")[2][1358] == 0, "Tailedge in HR5 box")
    for case in ("Arts", "Third"):
        slot = read_save(path / case / "save/save_0/system")[3]
        require(struct.unpack_from("<3H", slot, 0x23a59) == (78, 0, 0), "Dragonstake II lost")
    require(read_save(path / "Second/save/save_0/system")[1:] ==
            read_save(path / "Restart/save/save_0/system")[1:], "Reload altered saved data")
    return result, prices


def verify_quest_saves(path):
    """Reconcile recorded counter runs. Reward drops are specific to these saves."""
    hub = (path / "Hub/before/system").read_bytes()
    require((path / "Ranks/before/system").read_bytes() == hub, "Different HR83 source")
    arena = bytearray(hub)
    flag = 0x18cc9c + 0x2c56d + 1390 // 8
    arena[flag] |= 1 << (1390 % 8)
    require(arena != hub and (path / "G4/before/system").read_bytes() == arena,
            "Arena fixture must change only request 1390")
    require((path / "Trial/before/system").read_bytes() ==
            (path / "Low/save/save_0/system").read_bytes(), "Different HR1 source")
    for case, rank, delta, gains in [
        ("Low", 1, 1500, {}),  # chief allowance, then a zero-fee abandonment
        ("Trial", 1, 12, {222: 3, 410: 2, 45: 2, 56: 2, 259: 1}),
        ("Ranks", 83, 12, {45: 2, 56: 2, 259: 2}),
        ("Hub", 83, 12, {45: 4, 259: 1, 410: 1}),  # two refunds, then G1 clear
        ("G4", 83, -5700, {}),
    ]:
        before, after = path / case / "before", path / case / "save/save_0"
        h0, z0, items0, s0 = read_save(before / "system")
        h, z, items, s = read_save(after / "system")
        require(h0 == h == rank and z-z0 == delta, case + " rank or reward mismatch")
        require(items == items0 + Counter(gains) and s[BOX] == s0[BOX],
                case + " equipment or item drift")
        require(s0[0x23a59:0x23a5f] == s[0x23a59:0x23a5f], case + " Art change")
        if rank == 83:
            second = slice(0x18cc9c + 0x11f8c4, 0x18cc9c + 2*0x11f8c4)
            b0, b = ((d / "system").read_bytes() for d in (before, after))
            require(b0[41] == b[41] == 1 and b0[second] == b[second],
                    case + " second hunter changed")
            require((before / "mhgu_de_1.bin").read_bytes() ==
                    (after / "mhgu_de_1.bin").read_bytes(), case + " extension changed")
        yield dict(case=case, hr=h, zenny_delta=z-z0, balance=z, box_gains=gains)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tables", type=Path, help="MHGU_Editor data directory")
    p.add_argument("--trials", type=Path, help="Isolated audit run directory")
    p.add_argument("--full-tree", type=Path, help="Isolated v0.2.0 smithy and quest run directory")
    args = p.parse_args()
    tree = catalog()
    items = {k for _, _, recipe in tree.values() for k in recipe}
    result = dict(levels=len(tree), forges=sum(v[1] is None for v in tree.values()),
                  upgrades=sum(v[1] is not None for v in tree.values()), distinct_items=len(items))
    if args.tables:
        evidence = sources(args.tables)
        result["no_carve_or_quest_match"] = sorted(k for k in items if not evidence[k])
        result["observed_sources"] = {k: sorted(evidence[k]) for k in sorted(items)}
        for item, rank in PART_REWARDS.items():
            evidence[item].add(rank)
        result["unresolved"] = sorted(k for k in items if not evidence[k])
        # Rank estimates include earlier materials retained from previous ranks.
        # They are evidence of sources, never a substitute for live unlock checks.
        def tier(key):
            _, parent, recipe = tree[key]
            ranks = [min((RANKS.index(r) for r in evidence[k]), default=3) for k in recipe]
            return max(ranks + ([tier(parent)] if parent else []))
        result["paths"] = [
            dict(key=k, weapon=name, parent=parent, materials=recipe,
                 source_tier=(*RANKS, "unknown")[tier(k)])
            for k, (name, parent, recipe) in tree.items()]
    if args.trials:
        result["purchases"] = list(transactions(args.trials, tree))
        result["followups"] = list(followups(args.trials))
    if args.full_tree:
        result["full_tree"], prices = verify_full_tree(args.full_tree, tree)
        result["quest_saves"] = list(verify_quest_saves(args.full_tree))
        for row in result.get("paths", []):
            row["zenny"] = prices[tuple(row["key"])]
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
