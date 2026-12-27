"""Replay sampled walks through the same C classifier that the expedition HUD compiles."""
import csv
from itertools import groupby
import json
from pathlib import Path
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
REVIEW=HERE.parents[1]/'Review/Expedition'
CAPTURE=REVIEW/'Traversal'


def verify_navigation():
    from field import LAB
    from navigation import region_segments
    generated=(LAB/'hud_src/hud.c').read_text()
    code=generated[generated.index('static const float centres[][2]'):generated.index('static void chart(')]
    routes=json.loads((LAB/'routes.json').read_text())
    assert region_segments(routes['paths']) in code
    assert (HERE/'field.h').read_text().split('FIELD_SEGMENTS')[1].split('static void chart(')[0] in code
    with (CAPTURE/'Route samples.csv').open(newline='') as f:
        samples=list(csv.DictReader(f))
    data=''.join(f"{r['x']} {r['y']} {r['z']}\n" for r in samples)
    code='#include <stdio.h>\n'+code+'''
int main(void){
    float x,y,z;
    while(scanf("%f%f%f",&x,&y,&z)==3)printf("%d\\n",region(x,y,z));
    return 0;
}
'''
    with tempfile.TemporaryDirectory(dir=LAB) as d:
        (Path(d)/'navcheck.c').write_text(code)
        subprocess.run(['wsl.exe','--cd',d,'--exec','x86_64-w64-mingw32-gcc',
                        '-O2','navcheck.c','-o','navcheck.exe'],check=True)
        labels=subprocess.run([str(Path(d)/'navcheck.exe')],input=data,capture_output=True,
                              check=True,text=True).stdout.splitlines()
    assert len(samples)==len(labels)
    result={}
    for edge,group in groupby(zip(samples,labels),lambda v:v[0]['phase']):
        changes=[k for k,g in groupby(int(label) for r,label in group)]
        result[edge]=changes
        assert changes==list(map(int,edge.split('-'))),(edge,changes)
    report=dict(scope='Replay of the generated HUD classifier on measured coordinates. No simulated movement.',
                samples=len(samples),labels=result)
    (CAPTURE/'Navigation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(f"Checked {len(labels)} positions on {len(result)} directed walks")


if __name__=='__main__':
    verify_navigation()
