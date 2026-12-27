"""Named, one-step Frontier smithy upgrades for the GU add-on."""
from frontier_attributes import RULES, AILMENTS


def attach_upgrade_tree(entries, roster, stats, recipes):
    for item in roster:
        key = item['id']
        entry = entries[key]
        targets = list(dict.fromkeys(item['next']))
        if any(child not in entries or child == key for child in targets):
            raise ValueError(f'Invalid upgrade from {key}')
        row = stats[key]
        entry['smithyStats'] = {
            'attack': int(row['true_raw']), 'affinity': int(row['affinity']),
            'defense': int(row['defense']), 'slots': int(row['slots']),
            'element': RULES[int(row['element_id'])][0], 'elementPower': int(row['element_raw']),
            'ailment': AILMENTS[int(row['ailment_id'])] or 'None', 'buildup': int(row['ailment_raw']),
            'reach': int(row['reach']), 'sharpnessProfile': int(row['sharpness_id']),
            'sharpnessLength': int(row['sharpness_max']),
        }
        entry['directUpgrades'] = targets
        entry['sourcePrice'] = recipes[key]['price']
