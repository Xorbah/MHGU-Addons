"""Validate user-supplied GU data and build material-bound development assets.

No game archive, executable, save or installed mod is modified. Output remains
outside a mod-install directory: class registration and attachment are unfinished.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'vendor'))
import arcpack
import fmod2gu
import mod
import nso
from build_starters import check_mod

MAIN_SHA = 'b3935415499549adaf4c0e89822831daa175cfd456a7990791c79be3997645ef'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_arc(data):
    require(len(data) >= 12 and data[:4] == b'ARC\0', 'Invalid ARC header')
    version, count = struct.unpack_from('<HH', data, 4)
    require(version == 17, 'Expected GU ARC version 17')
    end = 12 + count*80
    require(end <= len(data), 'Truncated ARC directory')
    seen, ranges = set(), []
    for i in range(count):
        name, kind, size, flags, offset = struct.unpack_from('<64s4I', data, 12+i*80)
        key = (name.split(b'\0')[0], kind)
        require(key not in seen, 'Duplicate ARC resource')
        seen.add(key)
        require(offset >= end and offset+size <= len(data), 'ARC payload outside file')
        ranges.append((offset, offset+size))
    ranges.sort()
    require(all(a[1] <= b[0] for a, b in zip(ranges, ranges[1:])), 'Overlapping ARC payloads')
    return arcpack.read(data)[1]


def read_table(data, stride):
    require(len(data) >= 8, 'Truncated table header')
    count = struct.unpack_from('<I', data, 4)[0]
    require(len(data) == 8 + count*stride, 'Table count/stride mismatch')
    return [data[8+i*stride:8+(i+1)*stride] for i in range(count)]


def mrl_info(data):
    require(len(data) >= 28, 'Truncated MRL header')
    magic, version, nm, nt, shader, to, mo = struct.unpack_from('<4s6I', data)
    require(magic == b'MRL\0' and version == 34, 'Unexpected GU MRL format')
    require(to+76*nt <= len(data) and mo+60*nm <= len(data), 'Truncated MRL arrays')
    textures = [(to+76*i+12, data[to+76*i+12:to+76*i+76].split(b'\0')[0].decode('ascii'))
                for i in range(nt)]
    hashes = [struct.unpack_from('<I', data, mo+60*i+4)[0] for i in range(nm)]
    return textures, hashes


def bind_material_paths(data, names):
    result = bytearray(data)
    for offset, name in mrl_info(data)[0]:
        new = names.get(name, name).encode('ascii')
        require(len(new) < 64, 'MRL texture path too long')
        result[offset:offset+64] = new.ljust(64, b'\0')
    return bytes(result)


def validate_asset(entries):
    textures = {name for name, kind, data in entries if kind == fmod2gu.T_TEX}
    materials = {name: data for name, kind, data in entries if kind == fmod2gu.T_MRL}
    for name, kind, data in entries:
        if kind != fmod2gu.T_MOD:
            continue
        require(name in materials, 'Model has no paired MRL')
        paths, hashes = mrl_info(materials[name])
        require(all(path in textures for _, path in paths), 'Unresolved material texture')
        require(all((zlib.crc32(n.encode('ascii')) ^ 0xffffffff) in hashes
                    for n in mod.parse(data)['material_names']), 'Unresolved model material')


def build_assets(native, config):
    template = native/'arc/weapon/w00/001.arc'
    template_bytes = template.read_bytes()
    entries = read_arc(template_bytes)
    models = [(n, d) for n, t, d in entries if t == fmod2gu.T_MOD]
    require(len(models) == 1, 'Expected one template model')
    old, original = models[0]
    material = mod.parse(original)['material_names'][0]
    catalog = {r['asset_key']:r for r in json.loads((ROOT/'assets/model_catalog.json').read_text())['models']}
    results = []
    for weapon in config['weapons']:
        cls = weapon['weapon_class']
        token = 'tfa001' if cls == 'tonfa' else 'msp001'
        new = 'weapon\\frontier_dev\\' + token + '\\' + token
        rename = {n: n.replace(old, new, 1) for n, _, _ in entries if n.startswith(old)}
        folder = ROOT/'assets/models'/weapon['asset_key']/'native'
        fm = next(folder.glob('*.fmod')).read_bytes()
        fs = next(folder.glob('*.fskl')).read_bytes()
        gm = fmod2gu.build_mod(fm, fs, material)
        geometry = check_mod(gm, fm, catalog[weapon['asset_key']]['joints'])
        bm, alpha = fmod2gu.gu_textures(next(folder.glob('*.png')).read_bytes())
        replacements = {(old, fmod2gu.T_MOD):gm, (old+'_BM', fmod2gu.T_TEX):bm,
                        (old+'_BM+A', fmod2gu.T_TEX):alpha}
        out = []
        for name, kind, data in entries:
            data = replacements.get((name, kind), data)
            if kind == fmod2gu.T_MRL:
                data = bind_material_paths(data, rename)
            out.append((rename.get(name, name), kind, data))
        validate_asset(out)
        packed = arcpack.build(out)
        require(read_arc(packed) == out, 'ARC roundtrip changed resources')
        dest = ROOT/'generated/gu/assets'/f'{cls}_starter.arc'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(packed)
        results.append({'weapon':weapon['key'], 'path':dest.relative_to(ROOT).as_posix(),
                        'sha256':sha(packed), 'resource_namespace':new, 'resources':len(out),
                        'template_sha256':sha(template_bytes), 'material':material,
                        'internal_references_valid':True, 'geometry':geometry,
                        'attachment_verified':False, 'runtime_registered':False})
    return results


def recipe(row, create):
    if create:
        level, number, display = struct.unpack_from('<3H', row)
        items = [dict(zip(('id','quantity','key'), struct.unpack_from('<HBB',row,6+4*i))) for i in range(4)]
        category, points = struct.unpack_from('<HH',row,22)
        scrap_offset = 26
    else:
        number, level = struct.unpack_from('<HH',row)
        display = None
        items = [dict(zip(('id','quantity'), struct.unpack_from('<HB',row,4+3*i))) for i in range(4)]
        category, points = struct.unpack_from('<HH',row,16)
        scrap_offset = 20
    scraps = [dict(zip(('id','quantity'), struct.unpack_from('<HH',row,scrap_offset+4*i))) for i in range(3)]
    return {'donor_equipment_number':number, 'mLv':level, 'display_flag':display,
            'items':[i for i in items if i['id']], 'category_id':category, 'category_points':points,
            'scraps':[s for s in scraps if s['id']]}


def bind_tables(native, config):
    paths = [native/'loc/arc/resident.arc', native/'arc/facility/blacksmith.arc']
    resident, smithy = [{n:d for n,t,d in read_arc(p.read_bytes())} for p in paths]
    sharpness = read_table(resident['table\\kireajiData'],14)
    results = []
    for weapon in config['weapons']:
        cls = 11 if weapon['weapon_class'] == 'tonfa' else 0
        base = read_table(resident[f'table\\weapon{cls:02}BaseData'],34 if cls == 11 else 33)[1]
        levels = read_table(resident[f'table\\weapon{cls:02}LevelData'],17 if cls == 11 else 15)
        creates = [recipe(r,True) for r in read_table(smithy[f'table\\weaponCreateW{cls:02}'],38)]
        processes = [recipe(r,False) for r in read_table(smithy[f'table\\weaponProcessW{cls:02}'],32)]
        rows = []
        for level in weapon['levels']:
            lv = level['level']
            found = [r for r in levels if r[4] == 1 and r[5] == lv]
            require(len(found) == 1, 'Ambiguous donor level')
            row = found[0]
            raw = struct.unpack_from('<H',row,8)[0]
            require(raw == level['attack'], 'Donor attack differs from starter plan')
            require(row[10:12] == b'\0\0' and row[-1] in ((0,1) if cls == 11 and 4 <= lv <= 7 else (0,)) and not any(row[12:-1]), 'Nonneutral donor')
            cumulative = list(struct.unpack('<7H', sharpness[row[6]]))
            require(cumulative == sorted(cumulative), 'Nonmonotonic sharpness row')
            recipes = [r for r in (creates if lv == 1 else processes)
                       if r['donor_equipment_number'] == 1 and r['mLv'] == lv]
            require(len(recipes) == 1, 'Ambiguous starter recipe')
            native_recipe = recipes[0]
            # Names remain descriptive labels from the starter plan. The locally
            # supplied archives contain numeric item IDs, not English item text.
            require([m['quantity'] for m in level['materials']] == [m['quantity'] for m in native_recipe['items']],
                    'Native recipe quantities differ from plan')
            require(sum(m['points'] for m in level['material_points']) == native_recipe['category_points'],
                    'Native recipe points differ from plan')
            require([m['quantity'] for m in level['scrap_rewards']] == [m['quantity'] for m in native_recipe['scraps']],
                    'Native scrap quantities differ from plan')
            sharp = dict(level['sharpness'], state='resolved_from_supplied_base_tables',
                         donor_class=cls, donor_equipment_number=1,
                         kire_type=row[6], kire_level=row[7], cumulative=cumulative,
                         effective_cap='engine_getter_not_yet_verified')
            level['sharpness'] = sharp
            for original, numeric in zip(level['materials'], native_recipe['items']):
                original['gu_item_id'] = numeric['id']
            for original, numeric in zip(level['scrap_rewards'], native_recipe['scraps']):
                original['gu_item_id'] = numeric['id']
            for original in level['material_points']:
                original['gu_category_id'] = native_recipe['category_id']
            rows.append({'level':lv, 'attack':raw, 'sharpness':sharp, 'recipe':native_recipe})
        results.append({'weapon':weapon['key'], 'donor_class':cls, 'donor_equipment_number':1,
                        'donor_model_id':struct.unpack_from('<H',base,4)[0],
                        'donor_base_price':struct.unpack_from('<I',base,12)[0],
                        'donor_max_level':base[9], 'our_max_level':len(rows), 'levels':rows})
    return {'schema_version':1, 'runtime_registered':False,
            'source_scope':'supplied base-game tables; DE runtime changes not observed',
            'item_names_independently_checked':False,
            'recipe_level_evidence':'Native mLv equals requested target tier; LV2/LV3 quantities match the existing plan.',
            'sources':[{'path':p.relative_to(native).as_posix(),'sha256':sha(p.read_bytes())} for p in paths],
            'weapons':results}


def build(data):
    main = (data/'exefs/main').read_bytes()
    require(sha(main) == MAIN_SHA, 'Wrong MHGU main revision')
    flags, segs, bss, bid = nso.parse(main)
    segments = []
    for i, (offset,size,raw) in enumerate(segs):
        require(hashlib.sha256(raw).digest() == main[0xa0+32*i:0xc0+32*i], 'NSO segment hash mismatch')
        segments.append({'segment':['text','ro','data'][i], 'memory_offset':offset, 'bytes':size, 'hash_valid':True})
    native = data/'romfs/nativeNX'
    resource_manifest, original_names = [], set()
    for path in sorted(native.rglob('*')):
        if not path.is_file():
            continue
        raw = path.read_bytes()
        row = {'path':path.relative_to(data).as_posix(), 'bytes':len(raw), 'sha256':sha(raw)}
        if path.suffix == '.arc':
            entries = read_arc(raw)
            row['resources_verified'] = len(entries)
            original_names.update((n,t) for n,t,d in entries)
        resource_manifest.append(row)
    config_path = ROOT/'config/starter_weapons.json'
    config = json.loads(config_path.read_text())
    bindings = bind_tables(native,config)
    assets = build_assets(native,config)
    for asset in assets:
        for name,kind,raw in read_arc((ROOT/asset['path']).read_bytes()):
            if name.startswith('weapon\\frontier_dev\\'):
                require((name,kind) not in original_names, 'New asset collides with supplied GU resources')
    report = {'main_sha256':sha(main),'build_id':bid.hex(),'segments':segments,
              'input_file_count':len(resource_manifest),'arc_count':sum('resources_verified' in r for r in resource_manifest),
              'resource_count':sum(r.get('resources_verified',0) for r in resource_manifest),
              'files':resource_manifest,'starter_assets':assets,'runtime_ready':False}
    dest = ROOT/'generated/gu';dest.mkdir(parents=True,exist_ok=True)
    (dest/'starter_bindings.json').write_text(json.dumps(bindings,indent=2)+'\n')
    (ROOT/'reports/gu_input_validation.json').write_text(json.dumps(report,indent=2)+'\n')
    config_path.write_text(json.dumps(config,indent=2)+'\n')
    return {k:report[k] for k in ('main_sha256','input_file_count','arc_count','resource_count','runtime_ready')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',required=True,type=Path,help='Folder containing exefs/main and romfs/nativeNX')
    print(json.dumps(build(parser.parse_args().data),indent=2))
