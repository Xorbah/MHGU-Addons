"""Audit recorded controller walks against the paths exported with this expedition."""
from collections import defaultdict
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math
import shutil

HERE = Path(__file__).resolve().parent
REVIEW = HERE.parents[1] / 'Review' / 'Expedition'
from field_paths import LAB_ROOT as LAB
DEST = REVIEW / 'Traversal'
SOURCE = LAB / 'walk-test'


def distance(a, b):
    return math.hypot(a[0]-b[0], a[2]-b[2])


def check(row, samples, path):
    if len(samples) != row['samples'] or len(samples) < 2:
        raise ValueError('Sample count mismatch')
    frames = [int(s['frame']) for s in samples]
    if sorted(frames) != frames or frames[0] < row['frame0'] or frames[-1] != row['frame1']:
        raise ValueError('Invalid frame interval')
    if any(s['room'] != '1' or int(s['hp']) <= 0 for s in samples):
        raise ValueError('Hunter fainted or left the connected field')
    points = [[float(s[k]) for k in 'xyz'] for s in samples]
    if not all(math.isfinite(v) for p in points for v in p):
        raise ValueError('Invalid position')
    if distance(points[0], path[0]) > 180 or abs(points[0][1]-path[0][1]) > 145:
        raise ValueError('Invalid starting point')
    if distance(points[-1], path[-1]) >= 158 or abs(points[-1][1]-path[-1][1]) >= 145:
        raise ValueError('Invalid landing')
    if max(distance(a,b) for a,b in zip(points,points[1:])) > 900:
        raise ValueError('Discontinuous position samples')
    if row['progress'] < .93 or points[-1] != row['end']:
        raise ValueError('Incomplete crossing')
    return max(b-a for a,b in zip(frames,frames[1:]))


def write_csv(name, records):
    with (DEST / name).open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def report(batches):
    paths = {}
    for link in json.loads((REVIEW / 'Routes.json').read_text())['paths']:
        a,b = link['areas']
        paths[f'{a}-{b}'] = link['points']
        if (a,b) != (10,3):
            paths[f'{b}-{a}'] = link['points'][::-1]
    # These walks belong to the original collision. The active field has
    # its own archive checks after the Area 2 floor repair.
    archive = json.loads((DEST/'Recorded archive.json').read_text())
    active = json.loads((REVIEW/'Archive checks.json').read_text())
    if (LAB/'frontier/routes.json').read_bytes() != (REVIEW/'Routes.json').read_bytes():
        raise ValueError('Route data has changed')
    for profile in ['frontier', 'qa2', 'qa3']:
        expected = active if profile == 'frontier' else archive
        file = LAB / profile / 'mods/Connected Frontier/romfs/nativeNX/loc/arc/stage/map_com/m01.arc'
        with file.open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != expected['map_sha256']:
                raise ValueError('Different collision data in ' + profile)
    records = {}
    attempts = []
    for batch in batches:
        by_edge = defaultdict(list)
        with (SOURCE / (batch+'.csv')).open(newline='') as f:
            for s in csv.DictReader(f):
                # In one recording the frame-rate target line followed a position
                # read in the same buffer. Recover its frame from the raw log.
                if int(s['frame']) < 100 and (SOURCE/(batch+'-frame-source.txt')).exists():
                    import re, struct
                    log=(SOURCE/(batch+'-frame-source.txt')).read_text().splitlines()
                    assert log[-1]==','.join(s.values())
                    for index, keys in [(1,'xyz'),(3,('monsterX','monsterY','monsterZ'))]:
                        words=log[index].split(': ')[-1].split()
                        assert len(words)==3
                        assert [round(struct.unpack('>f',bytes.fromhex(x))[0],2) for x in words] == [float(s[k]) for k in keys]
                    s['frame']=re.fullmatch(r'.*\[control\] frame (\d+)',log[0])[1]
                by_edge[s['phase']].append(s)
        for line in (SOURCE / (batch+'.jsonl')).read_text().splitlines():
            row = json.loads(line)
            edge = row['edge']
            attempts.append(dict(batch=batch, **{k:v for k,v in row.items() if k != 'end'}))
            if row['verdict'] != 'walked':
                continue
            samples = by_edge[edge]
            gap = check(row, samples, paths[edge])
            records[edge] = batch,row,samples,gap

    results, trace = [], []
    (DEST/'Trails').mkdir(exist_ok=True, parents=True)
    for edge,path in paths.items():
        if edge not in records:
            continue
        batch,row,samples,gap = records[edge]
        a,b = map(int,edge.split('-'))
        results.append(dict(start=a, finish=b, batch=batch, samples=len(samples),
                            firstFrame=samples[0]['frame'], lastFrame=samples[-1]['frame'],
                            largestFrameGap=gap, endDistance=row['endDistance'], room=1))
        trace.extend(dict(batch=batch, **s) for s in samples)
        photo = SOURCE / 'shots' / ('T'+batch+'_'+edge.replace('-','_')+'_1.png')
        shutil.copyfile(photo, DEST / 'Trails' / (edge+'.png'))
    write_csv('Crossings.csv', results)
    write_csv('Route samples.csv', trace)
    write_csv('Attempts.csv', attempts)
    complete = {tuple(sorted(map(int,edge.split('-')))) for edge in records}
    summary = {
        'scope': 'Separate automated controller walks with a test placement at each start. Frame samples exclude placements.',
        'map_sha256': archive['map_sha256'], 'links_walked': len(complete),
        'directions_walked': len(records), 'directions_expected': len(paths),
        'remaining': sorted(set(paths)-set(records)), 'samples': len(trace),
        'hunter_rooms': sorted({int(s['room']) for s in trace}),
        'attempts': len(attempts), 'unsuccessful_attempts': sum(a['verdict'] != 'walked' for a in attempts),
        'one_way': [10,3], 'batches': batches
    }
    print(json.dumps(summary,indent=2))
    (DEST/'Checks.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batches',nargs='+',help='Capture IDs in chronological order')
    report(parser.parse_args().batches)
