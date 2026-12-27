"""Supplemental evidence for Tandem receipt 86 and marker 5964. No audit overrides."""
import json
import math
from pathlib import Path
import sys

from drift_metrics import _ms, _delta

BASE = Path(__file__).resolve().parents[2]/'Review/Expedition/Tandem/Live'


def _dt(a,b):
    return _delta(_ms(a[0]),_ms(b[0]))


def _inspect(path,guest):
    # Keep all intervening log lines for the strict send/queue adjacency check.
    lines = path.read_text(encoding='utf-8-sig',errors='replace').splitlines()
    direction = 'received' if guest else 'sent'
    seq = [i for i,line in enumerate(lines) if f'[field-loss] {direction} 86 amount ' in line]
    if len(seq)!=1:
        raise ValueError(f'{path.name}: expected exactly one neutral receipt 86')
    i = seq[0]
    fields = lines[i].split()
    display = lines[i-1 if guest else i+1].split()
    assert fields[5]=='7' and display[1:5]==['[damage]','unassigned','7','target']
    assert display[-2:]==['tone','3']
    if guest:
        anchor = lines[i-2].split()
        assert anchor[1:4]==['[field-anchor]','86','center']
        assert list(map(float,anchor[8:11]))==[0.,110.,0.]
    prior = [line.split() for line in lines[max(0,i-200):i] if '[glide]' in line]
    assert prior and 0<=_dt(fields,prior[-1])<=50
    changes = [(a,b) for a,b in zip(prior,prior[1:]) if 0<=_dt(fields,b)<=300 and a[7]!=b[7]]
    (a,b), = changes
    assert int(a[2])+1==int(b[2]) and [int(a[7]),int(b[7])]==[1070,1063]
    assert all(d[7]=='1063' for d in prior if int(d[2])>=int(b[2]))
    x,y,z = map(float,prior[-1][10:13])
    error = math.dist((x,y+110,z),list(map(float,display[7:10])))
    assert error<1 and (not guest or math.dist((x,y,z),list(map(float,anchor[4:7])))<.1)
    screen = list(map(float,display[11:13]))
    queue_ms = _dt(fields,display) if guest else _dt(display,fields)
    assert 0<=queue_ms<=50
    receipt = dict(packet=direction,packet_time=fields[0],packet_line=i+1,queue_time=display[0],
                   queue_line=i if guest else i+2,queue_gap_ms=queue_ms,within_standard_10ms=queue_ms<=10,
                   native_frames=[int(a[2]),int(b[2])],native_hp=[int(a[7]),int(b[7])],
                   anchor_error=round(error,3),screen=screen,inside_viewport=all(0<=v<=1 for v in screen))
    markers = [j for j,line in enumerate(lines) if '[field-track]' in line]
    final = lines[markers[-1]].split()
    matches = [j for j in markers if lines[j].split()[3]=='5964']
    marker = dict(last_serial=int(final[3]),last_marker_time=final[0],log_end=lines[-1][:14],sample=None)
    if matches:
        j, = matches
        w = lines[j].split()
        marker['sample'] = dict(time=w[0],line=j+1,hp=int(w[5]),position=list(map(int,w[7:10])))
        if guest:
            assert w[10]=='native'
            marker['sample']['native_hp'] = int(w[11])
            draws = [line.split() for line in lines[j+1:j+80] if '[glide]' in line][:2]
            marker['following_draws'] = [dict(frame=int(d[2]),time=d[0],hp=int(d[7]),
                                               delay_ms=_dt(d,w)) for d in draws]
    return receipt,marker


def analyze(folder=BASE):
    h,hm = _inspect(Path(folder)/'HunterA.txt',False)
    g,gm = _inspect(Path(folder)/'HunterB.txt',True)
    age = _delta(_ms(g['packet_time']),_ms(h['packet_time']))
    assert 0<=age<=50
    a,b = hm['sample'],gm['sample']
    status = 'missing_evidence'
    if a and b:
        status = 'match' if (a['hp'],a['position'])==(b['hp'],b['position']) else 'conflict'
    elif b and hm['last_serial']<5964 and _delta(_ms(b['time']),_ms(hm['log_end']))>0:
        status = 'guest_after_host_snapshot'
    return dict(scope='Targeted supplemental check only. A queue entry does not prove a visible glyph. '
                'A missing host tail is not a matched marker. The strict audit remains unchanged.',
                receipt_86=dict(amount=7,host=h,guest=g,send_to_receipt_ms=age),
                marker_5964=dict(status=status,host=hm,guest=gm))


if __name__=='__main__':
    print(json.dumps(analyze(*sys.argv[1:]),indent=2))
