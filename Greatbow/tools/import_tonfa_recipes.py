"""Resolve Frontier forge and upgrade materials against the installed GU English item table."""
import argparse
import csv
import html
import json
import re
import struct
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def plain(markup):
    return html.unescape(re.sub('<[^>]*>', '', markup)).strip()

def build(game, pages, weapon='tonfa', extra_items=()):
    roster = json.loads((ROOT/f'generated/frontier_{weapon}_roster.json').read_text(encoding='utf8'))
    gmd = (game/'data/romfs/nativeNX/eng/table/itemData_eng.gmd').read_bytes()
    assert gmd[:4] == b'GMD\0'
    count, size = struct.unpack_from('<I',gmd,0x18)[0], struct.unpack_from('<I',gmd,0x20)[0]
    labels = gmd[-size:].split(b'\0')[:count:2]
    catalog = defaultdict(list)
    for i,label in enumerate(labels):
        if i: catalog[label.decode('utf8').casefold()].append(i)
    for item_id,label in extra_items:
        ids=catalog[label.casefold()]
        if item_id not in ids: ids.append(item_id)
    names = {r['id']:r for r in roster}
    data = {}
    for path in (pages/f'{weapon}.htm',pages/f'{weapon}_g.htm',pages/f'{weapon}_s.htm'):
        for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',path.read_text(encoding='utf8'),re.S):
            match = re.match(r'<td id="l([0-9A-F]{4})"',row)
            if not match: continue
            key = match[1]
            assert key in names and key not in data
            cells = re.findall(r'<td\b[^>]*>(.*?)</td>',row,re.S)
            price = re.match(r'\d+',plain(cells[6]))
            record = dict(name=names[key]['name'],model=names[key]['model'],price=int(price[0]) if price else None)
            for field,cell in zip(('forge','upgrade'),cells[7:9]):
                needs = []
                pattern = r'<a\b[^>]*?sozai\.htm\?([0-9A-Fa-f]+)[^>]*>([^<]+)</a>\s*x(\d+)'
                for item,label,quantity in re.findall(pattern,cell):
                    label=plain(label)
                    ids=catalog[label.casefold()]
                    needs.append(dict(frontier=item.upper(),name=label,quantity=int(quantity),gu=ids[0] if len(ids)==1 else None))
                remainder=plain(re.sub(pattern,'',cell))
                valid=bool(needs) and not remainder and len(needs)<=4 and all(q['gu'] and 0<q['quantity']<=255 for q in needs)
                record[field]=dict(materials=needs,verified=valid,unparsed=remainder)
            data[key]=record
    assert data.keys()==names.keys()
    return data

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('game','pages','output'):parser.add_argument(name,type=Path)
    parser.add_argument('--weapon',choices=('tonfa','magspike'),default='tonfa')
    args=parser.parse_args()
    recipes=build(args.game,args.pages,args.weapon)
    args.output.write_text(json.dumps(recipes,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('Verified direct forges:',[(k,v['name']) for k,v in recipes.items() if v['forge']['verified']])

