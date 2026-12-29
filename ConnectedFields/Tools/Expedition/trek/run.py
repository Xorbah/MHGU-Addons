"""Regenerate or replay the Jurassic Frontier ground paths in an external folder."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[var] = "1"

HERE = Path(__file__).resolve().parent
SOURCES = ("travel_floor_v2.h", "travel_join.h", "trek_route.h")
REASONS = ("arrived", "start_declined", "lost_ground", "wall", "lost_approach",
           "projection_or_station", "timeout", "entered_lower_shelf", "ended_stride_record")


def fingerprint(path):
    return sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def stats(rows):
    c = Counter(REASONS[int(r["code"])] for r in rows)
    admitted = len(rows)-c["start_declined"]
    return dict(trials=len(rows), counts=dict(c),
                over_2200_updates=sum(int(r["tick"])+1>2200 and r["code"]=="0" for r in rows),
                over_3300_updates=sum(int(r["tick"])+1>3300 and r["code"]=="0" for r in rows),
                pass_pct=round(c["arrived"]*100/len(rows), 2) if rows else None,
                admitted_pass_pct=round(c["arrived"]*100/admitted, 2) if admitted else None,
                decline_pct=round(c["start_declined"]*100/len(rows), 2) if rows else None,
                worst_xz_offset=round(max((float(r["peak_offset"]) for r in rows), default=0.),3))


def summarize(rows):
    bend = [r for r in rows if int(r["tape"])>=3]
    rows = [r for r in rows if int(r["tape"])<3]
    sage = [r for r in rows if int(r["frame"]) in (16961,16965,20900)]
    rows = [r for r in rows if int(r["frame"]) not in (16961,16965,20900)]
    oak = [r for r in rows if r["from"]=="1" and int(r["frame"])>0]
    rows = [r for r in rows if r["from"]!="1" or int(r["frame"])<=0]
    reverse_cases = [r for r in rows if int(r["frame"])<=-100]
    rows = [r for r in rows if int(r["frame"])>-100]
    departure_cases = [r for r in rows if r["frame"]=="39030"]
    rows = [r for r in rows if r["frame"]!="39030"]
    def group(mode, speed=None, capture=False):
        return stats([r for r in rows if r["mode"]==str(mode) and r["frame"]!="0"
                      and (speed is None or r["speed"]==str(speed))
                      and (not capture or int(r["frame"])>0)])
    measured = {r["frame"]:dict(original=float(r["original_step_y"]),
                                modeled=float(r["max_step_y"]),shelf_gap=float(r["shelf_gap"]),
                                end_station=float(r["station"]),code=int(r["code"]),
                                extra_steps=int(r["extra_steps"]))
                for r in bend if r["tape"]=="3"}
    return dict(sage_bend=dict(tests=stats(bend),measured=measured,
                               worst_gap=max(float(r["shelf_gap"]) for r in bend)),
                sage_1_to_5=stats(sage),
                sage_by_frame={str(f):stats([r for r in sage if int(r["frame"])==f])
                               for f in (16961,16965,20900)},
                oak_1_to_5=stats(oak),
                oak_by_frame={str(f):stats([r for r in oak if int(r["frame"])==f])
                              for f in sorted({int(r["frame"]) for r in oak})},
                reverse_1_to_5=stats(reverse_cases),
                reverse_by_speed={str(s):stats([r for r in reverse_cases if int(r["speed"])==s])
                                  for s in (20,35,52,65)},
                departure_5_to_1={name:stats([r for r in departure_cases if int(r["mode"])==mode])
                                  for mode,name in ((0,"unaligned"),(5,"aligned"),(6,"aligned_turn_slowing"))},
                stations=stats([r for r in rows if r["frame"]=="0"]),
                unaligned=group(0), aligned=group(5), aligned_recorded=group(5,capture=True),
                aligned_by_speed={str(s):group(5,s) for s in (20,35,52,65)},
                measured_prefix=stats([r for r in rows if r["mode"]=="5" and r["tape"]=="1"]),
                aligned_turn_slowing=group(6))


def _run(cmd,work):
    return subprocess.run(list(map(str,cmd)),check=True,cwd=work,text=True,
                          stdout=subprocess.PIPE).stdout


def _compile(cc, source, include, work):
    exe = work/(source.stem+(".exe" if os.name=="nt" else ""))
    cmd = [cc]
    if Path(cc).stem.lower()=="zig":
        cmd.append("cc")
    _run([*cmd,"-O1","-std=c11","-I",include,source,"-o",exe,"-lm"],work)
    return exe


def _headers(g, out, reference):
    from spines import generate
    import approaches
    data,spine = generate(g)
    table,meta = approaches.generate(g,data)
    out.mkdir(parents=True,exist_ok=True)
    changed = []
    for name,text in ((SOURCES[0],spine),(SOURCES[1],table)):
        path = out/name
        if path.exists() and path.read_text(encoding="ascii")!=text:
            raise FileExistsError(f"Existing non-identical output {path}")
        if not path.exists():
            path.write_text(text,encoding="ascii",newline="\n")
        if fingerprint(path)!=fingerprint(reference/name):
            changed.append(name)
    if changed:
        raise ValueError("Rebuilt headers differ from reference: "+", ".join(changed))
    return dict(approaches=meta,spines={k:{j:t for j,t in r.items() if j!="points"}
                                       for k,r in data.items()})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collision",type=Path,default=os.environ.get("TREK_COLLISION"))
    parser.add_argument("--tools",type=Path,default=os.environ.get("TREK_TOOLS"),
                        help="Directory with the user's arcpack.py and sbc.py readers")
    parser.add_argument("--expedition",type=Path,default=os.environ.get("TREK_EXPEDITION",HERE.parent))
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--cc",default=os.environ.get("CC","cc"),help="Compiler executable, including zig")
    parser.add_argument("--rebuild",action="store_true",help="Also regenerate and compare the two data headers")
    parser.add_argument("--joins-only",action="store_true",help="Test the baked tables without local game data")
    args=parser.parse_args()
    if args.joins_only and args.rebuild:
        parser.error("--joins-only and --rebuild cannot be combined")
    if not args.joins_only and args.collision is None:
        parser.error("Provide the local collision archive, or use --joins-only")
    out = args.output.resolve()
    expedition = args.expedition.resolve()
    if out==expedition or out==HERE or HERE in out.parents or expedition in out.parents:
        parser.error("Use a separate output folder outside Expedition")
    out.mkdir(parents=True,exist_ok=True)
    if args.tools:
        sys.path.insert(0,str(args.tools.resolve()))
    if Path(args.cc).is_file():
        args.cc=str(Path(args.cc).resolve())
    report = dict(headers={name:fingerprint(expedition/name) for name in SOURCES})
    if not args.joins_only:
        from travel_floor import FloorRoutes
        g=FloorRoutes(args.collision)
        report.update(collision=g.sha,registered_trails=g.route_sha)
        if args.rebuild:
            report["rebuild"]=_headers(g,out/"generated",expedition)
    with tempfile.TemporaryDirectory(prefix="trek-test-",dir=out) as tmp:
        work=Path(tmp)
        test=_compile(args.cc,HERE/"test_join.c",expedition,work)
        report["joins"]=_run([test],work).splitlines()
        print(*report["joins"][:4],sep="\n",flush=True)
        if not args.joins_only:
            # Extracted geometry is confined to the temporary test directory.
            g.t.astype("<f4").tofile(work/"test_ground.bin")
            g.walls.astype("<f4").tofile(work/"test_walls.bin")
            test=_compile(args.cc,HERE/"test_trek_route.c",expedition,work)
            report["runs"]={}
            all_rows=[]
            for base,scale,upper in ((0x480,1.,1),(0x580,1.,1),(0x400,2.4,1),
                                     (0x480,2.4,1),(0x580,2.4,1),(0x480,2.4,0),(0x580,2.4,0)):
                name=f"{base:#x}x{scale:g}_"+("upper" if upper else "nearest")
                text=_run([test,base*scale,upper],work)
                rows=list(csv.DictReader(io.StringIO(text)))
                if len(rows)!=622:
                    raise ValueError(f"Missing trials in {name}: {len(rows)}")
                summary=summarize(rows)
                if base==0x580 and scale==2.4:
                    check=summary["sage_bend"]
                    if (check["tests"]["counts"]!={"arrived":10}
                            or set(check["measured"])!={"22150","22345"}
                            or check["worst_gap"]>20. or
                            any(not 60.<v["original"]<65. or v["modeled"]>25.
                                for v in check["measured"].values())):
                        raise AssertionError(f"Lost the Area 5 bend at {name}: {check}")
                    if (summary["sage_1_to_5"]["counts"]!={"arrived":28} or
                            summary["oak_1_to_5"]["counts"]!={"arrived":232} or
                            summary["reverse_1_to_5"]["counts"]!={"arrived":64}):
                        raise AssertionError(f"Lost an Area 1 return at {name}")
                if base in (0x480,0x580) and scale==2.4 and upper:
                    if summary["departure_5_to_1"]["aligned"]["counts"]!={"arrived":8}:
                        raise AssertionError(f"Lost measured 5 to 1 departure at {name}")
                    if summary["reverse_1_to_5"]["counts"]!={"arrived":64}:
                        raise AssertionError(f"Lost an Area 1 departure at {name}")
                    if base==0x580 and summary["aligned"]["counts"]!={"arrived":72}:
                        raise AssertionError("An unthrottled approach failed with the nominal steering settings")
                    if base==0x580 and (len(summary["oak_by_frame"])!=29 or
                         any(s["counts"]!={"arrived":8} or s["over_3300_updates"]
                             for s in summary["oak_by_frame"].values())):
                        raise AssertionError("Lost a measured Oak return under nominal steering")
                    if base==0x580 and (summary["sage_1_to_5"]["counts"]!={"arrived":28}
                                        or summary["sage_1_to_5"]["over_3300_updates"]):
                        raise AssertionError("Lost a measured Sage approach under nominal steering")
                report["runs"][name]=summary
                print(name,summary["aligned"]["counts"],summary["aligned_by_speed"]["52"]["counts"],flush=True)
                all_rows.extend(dict(run=name,**r) for r in rows)
            with (out/"replay.csv").open("w",newline="",encoding="ascii") as fp:
                writer=csv.DictWriter(fp,fieldnames=list(all_rows[0]))
                writer.writeheader()
                writer.writerows(all_rows)
    (out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
