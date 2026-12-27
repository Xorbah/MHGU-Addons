"""Read stage connectivity and report conversion risks without changing any game data."""
import json
import re
from connections import Networks
from gates import plan, check_plan
from field import GAME, HERE, MAP, entries, sis, sbc


def survey(source):
    code=source.stem
    rows=entries(source)
    rooms={}
    unsupported=[]
    for name,t,b in rows:
        if t!=0x65375d5:continue
        m=re.search(rf'{code}a(\d+)d-info$',name)
        if not m:continue
        area=int(m[1])
        if area in rooms:raise ValueError(f'Duplicate room {area}')
        records=sis.parse(b)['sec']
        rooms[area]=records
    if not rooms:return dict(stage=code,issues=['No supported day room records'])
    exits={i:[r[17] for r in s[1]] for i,s in rooms.items()}
    net=Networks.read(exits)
    # A flat list of connected room IDs would lose which physical gate to inspect.
    gate_records=plan(rooms)
    gate_check=check_plan(gate_records,rooms)
    missing_arrivals=[(g['origin'],g['target'],g['index'],g['variant']) for g in gate_records
                      if len(g['arrivals'])!=1]
    assets={}
    for light in ('d','n'):
        folder=GAME/'arc/stage'/(code+light)
        if not folder.is_dir():continue
        assets[light]=[i for i in net.rooms if (folder/f'a{i:02}.arc').is_file()]
        if set(assets[light])!=set(net.rooms):
            unsupported.append(f'Check missing {light} stage archives')
    absent=[]
    for i in net.rooms:
        for suffix in ['g00','w00']:
            if not any(t==sbc.T_SBC and f'{code}a{i:02}d' in n and n.endswith(suffix) for n,t,b in rows):
                absent.append([i,suffix])
    if absent:unsupported.append('Missing ground or wall collision')
    if not net.trails:unsupported.append('No linked trails')
    if net.parallel:unsupported.append('Preserve multiple gates between the same rooms')
    if net.missing:unsupported.append('Review unresolved exit targets')
    if net.one_way:unsupported.append('Fit one-way landings')
    if missing_arrivals:unsupported.append('Check missing arrival points')
    if 0 not in net.rooms:unsupported.append('Identify camp')
    elif net.unreachable(0) or net.unreachable(0,True):unsupported.append('Review camp reachability')
    return dict(stage=code,rooms=net.rooms,exits=net.directions,trails=net.trails,
                gates=gate_records,gate_check=gate_check,one_way=net.one_way,parallel=net.parallel,unresolved=net.missing,
                arrival_missing=missing_arrivals,assets=assets,collision_missing=absent,
                issues=unsupported)


if __name__=='__main__':
    result=[]
    for source in sorted(MAP.parent.glob('m[0-9][0-9].arc')):
        try:row=survey(source)
        except (ValueError,KeyError,IndexError,AssertionError) as exc:
            row=dict(stage=source.stem,issues=[f'Parser review needed {type(exc).__name__} {exc}'])
        print(row['stage'],len(row.get('rooms',[])),len(row.get('trails',[])),len(row.get('one_way',[])),row['issues'],flush=True)
        result.append(row)
    path=HERE.parents[1]/'Review/Expedition/Refinement'
    path.mkdir(exist_ok=True,parents=True)
    (path/'Map survey.json').write_text(json.dumps(result,indent=2)+'\n')
