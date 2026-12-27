"""Compile the HUD's actual C policy, then feed it the preserved owner timeline."""
import json
import subprocess
import tempfile
from pathlib import Path
from verify_followup import seconds

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'Review/Expedition'
REVIEW=BASE/'Refinement'


def replay():
    lines=(BASE/'Follow-up/Retest/HunterA.txt').read_text().splitlines()
    events=[]
    hits=total=credited=0
    previous=None
    losses=[]
    for line in lines:
        if '[field-hit] sent ' in line:kind='H'
        elif '[field-track] sent ' in line:kind='S'
        else:continue
        at=seconds(line)
        n=int(line.split()[5])
        events.append(f'{at:.3f} {kind} {n}\n')
        if kind=='H':
            hits+=1
            total+=n
            credited+=n
        elif previous!=n:
            if previous is None:assert n==1400
            elif previous-n!=credited:
                losses.append((at,previous-n-credited))
            previous=n
            credited=0
    assert previous==0 and hits==698 and total==1389
    assert len(losses)==11 and all(value==1 for _,value in losses)
    # Keep the shell command independent of the Windows workspace path.
    import tarfile
    with tempfile.TemporaryFile() as packed:
        with tarfile.open(fileobj=packed,mode='w') as tar:
            for name in ('test_loss.c','loss.h','stall_credit.h','pair_loss.h','pair_hits.h','receipt.h','pair_receipt.h','test_track.c','test_receipt.c',
                         'pair_track.h','test_replica.c','replica.h'):
                tar.add(HERE/name,arcname=name)
            trace=''.join(events).encode()
            import io
            entry=tarfile.TarInfo('replay')
            entry.size=len(trace)
            tar.addfile(entry,io.BytesIO(trace))
            local=BASE/'Refinement/Local'
            def numbered(name,verb):
                return {int(row.split()[3]):int(row.split()[5])
                        for row in (local/(name+'.txt')).read_text().splitlines()
                        if any('[field-'+key+'] '+verb in row for key in ('hit','loss'))}
            sent=numbered('HunterA','sent')
            received=numbered('HunterB','received')
            assert set(sent)-set(received)=={46,47,48,49}
            history=''.join(f'{seq} {n} {int(seq in received)}\n' for seq,n in sorted(sent.items())).encode()
            entry=tarfile.TarInfo('history')
            entry.size=len(history)
            tar.addfile(entry,io.BytesIO(history))
        packed.seek(0)
        script="""set -eu
dir=$(mktemp -d /tmp/field-loss.XXXXXXXX)
cd "$dir"
tar -xf -
for name in test_track test_replica test_loss test_receipt; do
  cc -Wall -Wextra -Werror -std=c11 "$name.c" -lm -o "$name"
done
./test_track >&2
./test_replica >&2
./test_receipt < history >&2
./test_loss < replay
"""
        output=subprocess.run(['wsl.exe','-d','Debian','--cd','/tmp','--exec','bash','-c',script],
                              stdin=packed,stdout=subprocess.PIPE,check=True).stdout.decode()
    rows=[]
    assert len(output.splitlines())==len(losses),output
    for (t,amount),line in zip(losses,output.splitlines()):
        when,n=line.split()
        lag=round(float(when)-t,3)
        assert int(n)==amount and .18<=lag<=.50,(line,t)
        rows.append(dict(at=t,amount=amount,delay_seconds=lag))
    return dict(source='Replay of Follow-up/Retest/HunterA.txt with simulated packet delivery',
                hp_samples=len(events)-hits,hunter_hits=hits,hunter_damage=total,
                additional_owner_and_guest_labels=len(rows),unassigned=sum(r['amount'] for r in rows),
                total=total+sum(r['amount'] for r in rows),losses=rows)


if __name__=='__main__':
    result=replay()
    REVIEW.mkdir(parents=True,exist_ok=True)
    (REVIEW/'Damage.json').write_text(json.dumps(result,indent=2)+'\n')
    print({k:v for k,v in result.items() if k!='losses'})
