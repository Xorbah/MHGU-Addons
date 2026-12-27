"""Verify the archived in-game examples against the installed stages."""
import json
from fern_paths import HERE, ROOT, REVIEW, archive, digest


def verify():
    package = json.loads((REVIEW/'Installed.json').read_text())
    assert digest(HERE.parent/'Start-Field.ps1')==package['launcher']
    gallery = (REVIEW/'Compare.html').read_text(encoding='utf-8')
    count = 0
    for name,row in package['builds'].items():
        assert digest(ROOT/('fern-field-'+name)/archive(name))==row['stage']
        assert row['backing']['after']['exposed']==0
        if name=='sync':
            continue
        live = json.loads((REVIEW/(name.title()+'.json')).read_text())
        assert live['stage']==row['stage'] and live['previous']==row['input']
        for where,shot in live['examples'].items():
            assert shot['distance']<=2 and f'value="{name}-{where}"' in gallery
            for when in ('before','after'):
                file = REVIEW/f'{name}-{where}-{when}.png'
                assert digest(file)==shot[when]['image_sha256']
                count += 1
    assert count==14 and gallery.count('<option value=')==count//2
    print('Verified 14 original screenshots, seven comparisons and three installed stage hashes.')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    verify()