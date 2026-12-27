"""Stage the supplied model pack and audit geometry, skinning and source hashes.

This generates an asset catalog, not game equipment IDs or an installable mod.
"""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'vendor'))
import fmod
import fskl


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def glb_arrays(data):
    magic, version, length = struct.unpack_from('<4sII', data)
    require((magic, version, length) == (b'glTF', 2, len(data)), 'Invalid GLB header')
    offset, chunks = 12, {}
    while offset < length:
        size, kind = struct.unpack_from('<I4s', data, offset)
        offset += 8
        require(offset + size <= length and kind not in chunks, 'Invalid GLB chunk')
        chunks[kind] = data[offset:offset+size]
        offset += size
    doc, binary = json.loads(chunks[b'JSON']), chunks[b'BIN\0']
    require(doc['buffers'][0]['byteLength'] <= len(binary), 'Missing binary data')
    arrays = []
    for a in doc['accessors']:
        require('sparse' not in a, 'Sparse accessor needs a separate decoder')
        view = doc['bufferViews'][a['bufferView']]
        dtype = np.dtype({5120:'i1', 5121:'u1', 5122:'<i2', 5123:'<u2',
                          5125:'<u4', 5126:'<f4'}[a['componentType']])
        columns = {'SCALAR':1, 'VEC2':2, 'VEC3':3, 'VEC4':4, 'MAT4':16}[a['type']]
        start = view.get('byteOffset', 0) + a.get('byteOffset', 0)
        stride = view.get('byteStride', columns * dtype.itemsize)
        end = start + (a['count']-1)*stride + columns*dtype.itemsize
        require(a['count'] > 0 and stride >= columns*dtype.itemsize, 'Invalid accessor dimensions')
        require(end <= view.get('byteOffset', 0)+view['byteLength'] <= len(binary), 'Accessor exceeds buffer')
        arr = np.ndarray((a['count'], columns), dtype=dtype, buffer=binary,
                         offset=start, strides=(stride, dtype.itemsize)).copy()
        require(np.isfinite(arr).all(), 'Nonfinite accessor')
        arrays.append(arr)
    return doc, arrays


def audit_model(folder, expected_joints):
    model = folder.name
    roots, bones = fskl.parse(next((folder/'native').glob('*.fskl')).read_bytes())
    require(len(bones) == expected_joints, f'{model}: unexpected skeleton')
    require([b['node'] for b in bones] == list(range(expected_joints)), 'Nonsequential native bones')
    for bone in bones:
        require(-1 <= bone['parent'] < expected_joints, 'Invalid bone parent')
        seen, node = set(), bone['node']
        while node != -1:
            require(node not in seen, 'Skeleton cycle')
            seen.add(node)
            node = bones[node]['parent']
    native = fmod.parse(next((folder/'native').glob('*.fmod')).read_bytes())
    triangle_count = 0
    for mesh in native:
        count = len(mesh['pos'])
        require(np.isfinite(np.array(mesh['pos'])).all(), 'Nonfinite native positions')
        for tri in fmod.triangles(mesh):
            require(all(0 <= x < count for x in tri[:3]), 'Native triangle out of range')
            triangle_count += 1
        for weights in mesh['weights']:
            for joint, weight in weights:
                joint = mesh['bones'][joint] if mesh['bones'] else joint
                require(0 <= joint < expected_joints and np.isfinite(weight) and weight >= 0,
                        'Invalid native skin weights')
    doc, arrays = glb_arrays((folder/(model+'.glb')).read_bytes())
    require(len(doc['skins']) == 1, 'Expected one GLB skin')
    skin = doc['skins'][0]
    require(len(skin['joints']) == expected_joints, 'GLB/native skeleton size mismatch')
    require(len(set(skin['joints'])) == expected_joints, 'Duplicate skin joint')
    require(all(0 <= j < len(doc['nodes']) for j in skin['joints']), 'Invalid skin node')
    require(len(arrays[skin['inverseBindMatrices']]) == expected_joints, 'Bind matrix count mismatch')
    glb_tris, vertices = 0, 0
    for mesh in doc['meshes']:
        for primitive in mesh['primitives']:
            require(primitive.get('mode', 4) == 4, 'Expected GLB triangle list')
            attributes = primitive['attributes']
            pos = arrays[attributes['POSITION']]
            joints = arrays[attributes['JOINTS_0']]
            weights = arrays[attributes['WEIGHTS_0']]
            indices = arrays[primitive['indices']]
            require(len(indices) % 3 == 0 and indices.max() < len(pos), 'GLB indices out of range')
            require(len(joints) == len(weights) == len(pos), 'Skin/vertex count mismatch')
            require(joints.min() >= 0 and joints.max() < expected_joints, 'GLB joint out of range')
            require((weights >= 0).all() and np.allclose(weights.sum(axis=1), 1, atol=1e-5),
                    'GLB weights not normalized')
            glb_tris += len(indices)//3
            vertices += len(pos)
    require(glb_tris == triangle_count, 'GLB/native triangle mismatch')
    return {'joints':expected_joints, 'roots':roots, 'parts':dict(Counter(b['part'] for b in bones)),
            'meshes':len(native), 'vertices':vertices, 'triangles':triangle_count}


def prepare(archive, destination=ROOT/'assets/models'):
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        seen = set()
        for item in z.infolist():
            if item.is_dir():
                continue
            rel = Path(item.filename).relative_to('Frontier_Weapon_Models')
            require('..' not in rel.parts and not rel.is_absolute(), 'Unsafe ZIP path')
            require(rel not in seen, 'Duplicate ZIP path')
            seen.add(rel)
            out, data = destination/rel, z.read(item)
            require(not out.exists() or out.read_bytes() == data, f'Refusing changed existing asset: {rel}')
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
    extraction = json.loads((destination/'extraction_manifest.json').read_text())
    names = list(csv.DictReader(io.StringIO((destination/'weapon_names.csv').read_text(encoding='utf-8-sig'))))
    catalog, checked_hashes = [], 0
    for source in extraction['models']:
        category = 'Tonfa' if source['weapon_class'] == 'Tonfa' else 'Magnet_Spike'
        model = Path(source['source_file']).stem
        folder = destination/category/model
        require(sha((folder/source['source_file']).read_bytes()) == source['source_sha256'], 'Packed source hash mismatch')
        checked_hashes += 1
        for file in source['files']:
            data = (destination/file['path']).read_bytes()
            require(len(data) == file['bytes'] and sha(data) == file['sha256'], 'Native file hash mismatch')
            checked_hashes += 1
        matching = [r for r in names if r['source_file'] == source['source_file']]
        require(matching, f'No equipment names for {model}')
        stats = audit_model(folder, 18 if category == 'Tonfa' else 11)
        catalog.append({'asset_key':f'{category}/{model}', 'source_model_id':source['model_id'],
            'gu_equipment_id':None, 'gu_class_id':None, 'source_equipment':matching,
            'glb':str((folder/(model+'.glb')).relative_to(ROOT)),
            'files':[{'path':str(p.relative_to(ROOT)), 'sha256':sha(p.read_bytes()), 'bytes':p.stat().st_size}
                     for p in sorted(folder.rglob('*')) if p.is_file()], **stats})
    require(len(catalog) == len({r['asset_key'] for r in catalog}), 'Duplicate model identity')
    require(sum(len(r['source_equipment']) for r in catalog) == len(names), 'Equipment coverage mismatch')
    output = {'schema_version':1, 'source_archive_sha256':sha(archive.read_bytes()),
              'models':sorted(catalog, key=lambda r:r['asset_key'])}
    (ROOT/'assets/model_catalog.json').write_text(json.dumps(output, indent=2, ensure_ascii=False)+'\n')
    report = {'models':len(catalog), 'classes':dict(Counter(r['asset_key'].split('/')[0] for r in catalog)),
              'source_equipment_records':len(names), 'verified_source_hashes':checked_hashes,
              'geometry_and_skin_checks':'passed', 'runtime_tested':False,
              'source_archive_sha256':output['source_archive_sha256']}
    (ROOT/'reports/model_validation.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    print(json.dumps(prepare(parser.parse_args().archive), indent=2))
