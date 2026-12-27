"""Build reviewable starter definitions and experimental GU model/texture files.

No executable patches, resource IDs or smithy records are emitted. The installed
game's tables and combined runtime module must bind these definitions first.
"""
import csv
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'vendor'))
import fmod
import fmod2gu
import mod
import tex
from prepare_models import require, sha


def validate(config, catalog):
    require(config['schema_version'] == 1, 'Unsupported starter schema')
    seen = set()
    for weapon in config['weapons']:
        key = weapon['key']
        require(key not in seen, 'Duplicate equipment identity')
        seen.add(key)
        require(weapon['weapon_class'] in ('tonfa', 'magnet_spike'), 'Unknown class')
        require(weapon['asset_key'] in catalog, 'Missing model')
        prefix = 'Tonfa/' if weapon['weapon_class'] == 'tonfa' else 'Magnet_Spike/'
        require(weapon['asset_key'].startswith(prefix), 'Wrong class model')
        require(all(v is None for v in weapon['runtime'].values()),
                'Runtime IDs require the combined-module integration, not this asset builder')
        levels = weapon['levels']
        require([r['level'] for r in levels] == list(range(1, len(levels)+1)), 'Nonsequential progression')
        previous = 0
        for i, row in enumerate(levels):
            require(type(row['attack']) is int and previous < row['attack'] <= 65535, 'Invalid attack progression')
            previous = row['attack']
            require(row['rarity'] == 1 and row['slots'] == 0, 'Unexpected starter tier')
            require(row['affinity_percent'] == 0 and row['element'] is None and row['status'] is None,
                    'Starter equipment should be neutral')
            require(row['next_level'] == (i+2 if i+1 < len(levels) else None), 'Broken upgrade edge')
            require(row['sharpness']['level'] == row['level'], 'Wrong sharpness reference tier')
            require(row['sharpness']['copy_from'] == weapon['reference']['weapon'], 'Wrong sharpness donor')
            require(row['cost_zenny'] > 0, 'Invalid cost')
            for material in row['materials'] + row['scrap_rewards']:
                require(type(material['quantity']) is int and material['quantity'] > 0, 'Invalid material quantity')
            for category in row['material_points']:
                require(type(category['points']) is int and category['points'] > 0, 'Invalid category points')
    require({w['weapon_class'] for w in config['weapons']} == {'tonfa', 'magnet_spike'}, 'Both starters required')


def check_mod(data, fm, expected_bones):
    parsed = mod.parse(data)
    require(parsed['version'] == 0xD4 and parsed['bones'] == expected_bones, 'Wrong GU model header')
    require(parsed['dataEnd'] + 4 == len(data), 'Incorrect MOD extent')
    native = fmod.parse(fm)
    positions = np.concatenate([np.array(m['pos']) for m in native]) @ fmod2gu.TURN.T + fmod2gu.VIEW_SHIFT
    low, high = positions.min(0), positions.max(0)
    cube = float((high-low).max())
    vertices = np.frombuffer(parsed['vb'], dtype=np.uint8).reshape(-1, 28)
    decoded = vertices[:, :6].copy().view('<i2').reshape(-1, 3)/32767*cube+low
    error = float(np.max(np.abs(decoded-positions)))
    require(error <= cube/32767*0.51, 'Position quantization exceeds expected error')
    weights = np.column_stack((vertices[:, 6:8].copy().view('<i2').reshape(-1)/32767,
                               vertices[:, 24:28].copy().view('<f2').reshape(-1, 2)))
    implied = 1-weights.sum(axis=1)
    require(np.isfinite(weights).all() and weights.min() >= 0 and implied.min() >= -0.001,
            'Invalid encoded weights')
    require(vertices[:, 16:20].max() < expected_bones, 'Encoded joint out of bounds')
    indices = np.frombuffer(parsed['ib'], dtype='<u2')
    require(all(i == 65535 or i < len(positions) for i in indices), 'Encoded index out of bounds')
    triangles = sum(len(fmod.triangles(m)) for m in native)
    require(sum(i != 65535 for i in indices) == 3*triangles, 'Triangle count changed')
    require(np.isfinite(np.array(parsed['local'])).all() and np.isfinite(np.array(parsed['invbind'])).all(),
            'Nonfinite bone matrix')
    return {'vertices':len(positions), 'triangles':triangles, 'bones':expected_bones,
            'max_position_error_cm':error, 'smallest_implied_fourth_weight':float(implied.min()),
            'structural_checks':'passed'}


def build():
    config = json.loads((ROOT/'config/starter_weapons.json').read_text())
    profiles = json.loads((ROOT/'config/combat_profiles.json').read_text())['profiles']
    catalog = {r['asset_key']:r for r in json.loads((ROOT/'assets/model_catalog.json').read_text())['models']}
    validate(config, catalog)
    results, equipment = [], []
    for weapon in config['weapons']:
        profile_name = weapon['combat_profile']
        require(profile_name == weapon['weapon_class'] and profile_name in profiles, 'Wrong combat profile')
        profile = profiles[profile_name]
        entry = catalog[weapon['asset_key']]
        folder = ROOT/'assets/models'/weapon['asset_key']/'native'
        output = ROOT/'assets'/weapon['weapon_class']/'experimental_model'
        output.mkdir(parents=True, exist_ok=True)
        fm = next(folder.glob('*.fmod')).read_bytes()
        fs = next(folder.glob('*.fskl')).read_bytes()
        # Historical standalone conversion. Material-bound ARC output is built
        # separately by bind_gu.py using the supplied GU template.
        data = fmod2gu.build_mod(fm, fs, 'frontier_starter_pending')
        checked = check_mod(data, fm, entry['joints'])
        (output/'starter.mod').write_bytes(data)
        bm, alpha = fmod2gu.gu_textures(next(folder.glob('*.png')).read_bytes())
        for name, texture in [('starter_BM.tex', bm), ('starter_BM+A.tex', alpha)]:
            header = tex.parse(texture)
            require(header['version'] == 0xA0, 'Wrong GU texture version')
            require(np.isfinite(tex.decode(texture)).all(), 'Texture readback failed')
            (output/name).write_bytes(texture)
        results.append({'weapon':weapon['key'], 'asset_key':weapon['asset_key'], **checked,
                        'textures_readback':'passed', 'runtime_tested':False,
                        'files':[{'path':str(p.relative_to(ROOT)), 'sha256':sha(p.read_bytes())}
                                 for p in sorted(output.iterdir()) if p.is_file()]})
        for level in weapon['levels']:
            equipment.append({'key':weapon['key'], 'name':weapon['name'],
                              'asset_key':weapon['asset_key'], 'combat_profile':profile_name,
                              'source_hit_kinds':profile['source_hit_kinds'],
                              'source_timing':profile.get('action_event_bindings'), **level})
    generated = ROOT/'generated'
    generated.mkdir(exist_ok=True)
    (generated/'starter_equipment.json').write_text(json.dumps({'schema_version':1,
        'status':'unbound_development_content', 'runtime_ready':False, 'equipment':equipment,
        'unresolved':['class/equipment/runtime resource registration',
                      'smithy/vendor/save hooks', 'combined executable module',
                      'hunter/weapon attachment and action/hit events']}, indent=2)+'\n')
    with (generated/'starter_equipment.csv').open('w', newline='', encoding='utf-8') as out:
        fields = ['name', 'level', 'attack', 'affinity_percent', 'rarity', 'slots', 'cost_zenny', 'asset_key']
        writer = csv.DictWriter(out, fieldnames=fields, extrasaction='ignore')
        writer.writeheader(); writer.writerows(equipment)
    report = {'starter_definitions':len(config['weapons']), 'equipment_levels':len(equipment),
              'models':results, 'runtime_ready':False, 'balance_playtested':False}
    (ROOT/'reports/starter_build.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


if __name__ == '__main__':
    print(json.dumps(build(), indent=2))
