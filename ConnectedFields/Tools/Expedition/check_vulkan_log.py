"""Summarize Recomp Vulkan log entries without loading game data or changing settings."""
import argparse
import json
from pathlib import Path
import re

STAMP = re.compile(r'^\[(\d\d:\d\d:\d\d\.\d{3})\] (.*)')
FAIL = re.compile(r'failed:\s*(-?\d+)\b',re.I)
EXIT = re.compile(r'^\[exit\] code (-?\d+)\b')


def audit(lines):
    losses, incidents, unknown = [], [], []
    active = pending = None
    exit_code = None
    chains = shots = 0
    for line in lines:
        match = STAMP.match(line)
        if not match:
            continue
        stamp, message = match.groups()
        if m := EXIT.match(message):
            exit_code = int(m[1])
        if message.startswith('[vk] swapchain '):
            chains += 1
            if active is not None:
                active['new_swapchain'] = stamp
                pending, active = active, None
            continue
        if message.startswith('[vk] saved shots/'):
            shots += 1
            if pending is not None:
                pending['next_capture'] = stamp
                pending = None
            continue
        if not (message.startswith('[vk]') or re.search(r'\bvk[A-Z]\w+\(',message)):
            continue
        failed = FAIL.search(message)
        if not failed:
            continue
        code = int(failed[1])
        if code == -4:
            losses.append(stamp)
        elif code == -1000001004:
            if active is None:
                active = dict(first=stamp,last=stamp,count=0,new_swapchain=None,next_capture=None)
                incidents.append(active)
                pending = None
            active['count'] += 1
            active['last'] = stamp
        else:
            unknown.append(dict(time=stamp,code=code))
    if losses:
        status = 'device_lost'
    elif active is not None:
        status = 'out_of_date_no_rebuild_observed'
    elif unknown:
        status = 'other_vulkan_failure'
    elif incidents:
        status = 'rebuilt_with_capture' if all(i['next_capture'] for i in incidents) else 'rebuilt_capture_unverified'
    else:
        status = 'no_recorded_error' if chains else 'no_swapchain_observed'
    return dict(status=status,exit_code=exit_code,swapchains=chains,captures=shots,
                device_lost=losses,out_of_date=incidents,other=unknown)


def check(path):
    with Path(path).open(encoding='utf-8-sig',errors='replace') as stream:
        return audit(stream)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('logs',nargs='+',type=Path)
    parser.add_argument('--require-clean',action='store_true',
                        help='Fail unless every run logged a swapchain, no Vulkan error and exit code zero')
    args=parser.parse_args()
    passed=True
    for path in args.logs:
        result=check(path)
        print(json.dumps(dict(run=path.parent.name,**result)))
        passed &= result['status']=='no_recorded_error' and result['exit_code']==0
    if args.require_clean and not passed:
        raise SystemExit(1)


if __name__=='__main__':
    main()
