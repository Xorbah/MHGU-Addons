"""Read-only audit of two mod ZIPs for file and IPS/IPS32 patch conflicts.

Does not prove compatibility: allocated IDs, hooks and resource references also
need a source-level review. Never attempts to concatenate or auto-merge modules.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def records(data):
    if data.startswith(b'IPS32'):
        width, marker = 4, b'EEOF'
    elif data.startswith(b'PATCH'):
        width, marker = 3, b'EOF'
    else:
        raise ValueError('Not an IPS or IPS32 patch')
    pos, result = 5, []
    while True:
        if data[pos:pos + width] == marker:
            pos += width
            if pos != len(data):
                raise ValueError('Trailing IPS data/truncation directive is unsupported')
            return result
        if pos + width + 2 > len(data):
            raise ValueError('Truncated IPS record or missing terminator')
        offset = int.from_bytes(data[pos:pos + width], 'big')
        size = int.from_bytes(data[pos + width:pos + width + 2], 'big')
        pos += width + 2
        if size:
            if pos + size > len(data):
                raise ValueError('Truncated IPS payload')
            payload = data[pos:pos + size]
            pos += size
        else:
            if pos + 3 > len(data):
                raise ValueError('Truncated IPS RLE record')
            count = int.from_bytes(data[pos:pos + 2], 'big')
            if count == 0:
                raise ValueError('Empty IPS RLE record')
            payload = bytes([data[pos + 2]]) * count
            pos += 3
        result.append((offset, payload))


def files(path):
    output = {}
    with zipfile.ZipFile(path) as z:
        for entry in z.infolist():
            if entry.is_dir():
                continue
            pieces = PurePosixPath(entry.filename.replace('\\', '/')).parts
            indexes = [i for i, x in enumerate(pieces) if x.lower() in ('exefs', 'romfs')]
            if not indexes:
                continue
            relative = '/'.join(pieces[indexes[0]:]).lower()
            if '..' in pieces or relative in output:
                raise ValueError('Unsafe/ambiguous mod archive path')
            if entry.file_size > 256 * 1024 * 1024:
                raise ValueError('Mod member exceeds audit size limit')
            output[relative] = z.read(entry)
    return output


def overlaps(left, right):
    result = []
    for a, av in left:
        for b, bv in right:
            lo, hi = max(a, b), min(a + len(av), b + len(bv))
            if lo < hi:
                result.append({'ips_offset': f'0x{lo:X}', 'length': hi - lo,
                               'same_patch_bytes': av[lo-a:hi-a] == bv[lo-b:hi-b]})
    return result


def audit(left_path, right_path):
    left, right = files(left_path), files(right_path)
    shared = []
    for name in sorted(left.keys() & right.keys()):
        shared.append({'path': name, 'identical': left[name] == right[name],
                       'left_sha256': sha(left[name]), 'right_sha256': sha(right[name])})
    collisions = []
    for ln, lb in left.items():
        if not ln.startswith('exefs/') or not ln.endswith('.ips'):
            continue
        for rn, rb in right.items():
            if not rn.startswith('exefs/') or not rn.endswith('.ips'):
                continue
            # Build ID names determine the executable the patch targets.
            if Path(ln).stem == Path(rn).stem:
                hits = overlaps(records(lb), records(rb))
                collisions.extend({'left_patch': ln, 'right_patch': rn, **h} for h in hits)
    modules = [s for s in shared if s['path'].startswith('exefs/subsdk') and not s['identical']]
    return {'schema_version': 1,
            'packages': [{'filename': p.name, 'sha256': sha(p.read_bytes())}
                         for p in (left_path, right_path)],
            'shared_paths': shared, 'module_conflicts': modules,
            'overlapping_patch_ranges': collisions,
            'safe_to_overlay': False if modules or collisions or any(not s['identical'] for s in shared) else None,
            'limitations': ['Only the two supplied package ZIPs were audited.',
                            'No overlap is not proof of runtime compatibility.',
                            'Module relocation, equipment IDs and shared state require source-level integration.',
                            'IPS offsets include the format header adjustment used by each mod; they are not runtime addresses.']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('left', type=Path)
    parser.add_argument('right', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.left, args.right)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'module_conflicts': len(report['module_conflicts']),
                      'patch_overlaps': len(report['overlapping_patch_ranges']),
                      'shared_paths': len(report['shared_paths']),
                      'safe_to_overlay': report['safe_to_overlay']}))
