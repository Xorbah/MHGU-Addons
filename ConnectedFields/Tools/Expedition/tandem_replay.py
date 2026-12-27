"""Replay historical ground and retry controls separately from Tandem live results."""
import json

from build_tandem import ARCHIVE, HERE, ACTIVE
from verify_ascent import replay
from verify_echo import replay as echo


def verify():
    if not __debug__:
        raise RuntimeError('Replay checks require assertions')
    code = (ACTIVE/'hud_src/combat.h').read_text()
    for policy in ('ascent.h', 'echo.h'):
        assert (HERE/policy).read_text().strip() in code, policy
    return dict(scope='Offline checks only, using earlier archived examples and the same rules as the local night trial. No live correction or network timing is inferred.',
                flight=replay(), ground=echo(ARCHIVE.parent/'Settle/Reef'))


if __name__ == '__main__':
    result = verify()
    (ARCHIVE/'Offline.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('Earlier flight replay', result['flight']['retry'])
    print('Earlier ground replay', result['ground']['actual_approvals'])
