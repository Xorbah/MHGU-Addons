"""Plan separately indexed SIS exits and arrivals before drawing any trails."""
from collections import Counter, defaultdict
from math import dist, isfinite
from struct import unpack_from


def position(record):
    xyz=unpack_from('<3f',record,4)
    if not all(map(isfinite,xyz)):raise ValueError('Non-finite gate coordinates')
    return xyz


def plan(sections):
    """A variant selects a spawn in another room. Never zip record lists."""
    exits=defaultdict(list)
    arrivals=defaultdict(list)
    for room,s in sorted(sections.items()):
        for i,record in enumerate(s[1]):
            radius,height=unpack_from('<ff',record,20)
            row=dict(origin=room,index=i,target=record[17],variant=record[16],
                     position=position(record),radius=radius,height=height)
            exits[room,row['target']].append(row)
        for i,record in enumerate(s[2]):
            if record[17]==255:continue  # quest start / cart
            arrivals[record[17],room,record[16]].append(
                dict(index=i,position=position(record),angle=unpack_from('<H',record,18)[0]))
    rows=[]
    for (a,b),gates in sorted(exits.items()):
        for gate in gates:
            choices=arrivals[a,b,gate['variant']]
            row=dict(gate,arrivals=choices,reverse=None,issues=[])
            rows.append(row)
            if b not in sections or a==b:row['issues'].append('invalid_target')
            if not choices:row['issues'].append('missing_arrival')
            if len(choices)>1:row['issues'].append('ambiguous_arrival')
            if sum(other['variant']==gate['variant'] for other in gates)>1:
                row['issues'].append('shared_arrival')
            if not exits.get((b,a)):row['issues'].append('one_way')
    table={(r['origin'],r['index']):r for r in rows}
    candidates={}
    for key,row in table.items():
        if row['issues']:continue
        # Compare distances within a single coordinate frame. Variant
        # numbers need not be symmetric across opposite directions.
        other=exits[row['target'],row['origin']]
        choices=sorted((dist(row['arrivals'][0]['position'],e['position']),e['index']) for e in other)
        if len(choices)>1 and choices[1][0]-choices[0][0]<1.:continue
        candidates[key]=(row['target'],choices[0][1])
    for key,row in table.items():
        if row['issues']:continue
        reverse=candidates.get(key)
        if reverse and candidates.get(reverse)==key:
            row['reverse']=reverse
        else:row['issues'].append('review_return')
    return rows


def check_plan(rows,rooms):
    """Require every record once, with a reciprocal or an explicit review reason."""
    table={(r['origin'],r['index']):r for r in rows}
    expected={(i,k) for i,s in rooms.items() for k in range(len(s[1]))}
    if set(table)!=expected or len(rows)!=len(table):raise ValueError('Missing or duplicate physical gate')
    for key,row in table.items():
        a,k=key
        record=rooms[a][1][k]
        b=record[17]
        if (b,record[16],position(record))!=(row['target'],row['variant'],tuple(row['position'])):
            raise ValueError('Changed exit identity')
        for choice in row['arrivals']:
            spawn=rooms[b][2][choice['index']]
            if (spawn[17],spawn[16],position(spawn))!=(a,record[16],tuple(choice['position'])):
                raise ValueError('Wrong arrival or variant')
        if row['issues']:
            if row['reverse'] is not None:raise ValueError('Unresolved return was paired')
            continue
        if len(row['arrivals'])!=1:raise ValueError('Unresolved arrival')
        reverse=table.get(tuple(row['reverse'] or ()))
        if not reverse or reverse['origin']!=b or reverse['target']!=a or tuple(reverse['reverse'] or ())!=key:
            raise ValueError('Return does not point back to the source exit')
    return dict(gates=len(rows),unique_arrivals=sum(len(r['arrivals'])==1 for r in rows),
                reciprocal_pairs=sum(r['reverse'] is not None for r in rows)//2,
                issues=dict(Counter(issue for row in rows for issue in row['issues'])))
