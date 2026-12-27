"""Compile the test-only transform into the existing simulated paired HUD."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

from duet_stall import instrument

HERE = Path(__file__).resolve().parent
from field_paths import WORK


def replay():
    env = os.environ.copy()
    for name in ('local','global'):
        env.setdefault(f'ZIG_{name.upper()}_CACHE_DIR',str(WORK/f'zig-{name}-cache'))
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        key, exe = folder/'enable probe', folder/'check.exe'
        # The simulated HUD provides its own Win32 lock stubs.
        preamble = r'''
typedef unsigned long DWORD;
#define INVALID_FILE_ATTRIBUTES ((DWORD)-1)
#define FILE_ATTRIBUTE_DIRECTORY 16
__declspec(dllimport) DWORD __stdcall GetFileAttributesW(const unsigned short *);
'''
        main = (HERE/'test_loss.c').read_text().replace('    check();','    check();trace=true;')
        pair = (HERE/'pair_loss.h').read_text()
        code = instrument(preamble+main.replace('#include "pair_loss.h"',pair),key)
        (folder/'probe.c').write_text(code)
        subprocess.run([str(WORK/'windows-tools/ziglang/zig.exe'),'cc','-std=c11',
                        '-O0','-UNDEBUG','-Wall','-Wextra','-Werror','-I',str(HERE),
                        'probe.c','-o',str(exe)],cwd=temp,env=env,check=True)

        def run(rows, role='test-host'):
            result = subprocess.run([str(exe)],input=rows,text=True,capture_output=True,
                                    cwd=temp,env=dict(env,MHGU_FIELD_LOCAL=role),check=True)
            return result.stdout

        sequence = '20 S 756\n20.03 S 749\n20.06 S 749\n20.35 S 749\n20.65 S 749\n20.68 S 749\n'
        assert '[duet-stall]' not in run(sequence)
        natural = run('20 S 756\n20.03 S 749\n21.63 S 749\n21.66 S 749\n')
        assert 'native confirmed' in natural and '21.660 7' in natural
        key.touch()
        for role in ('host','test-guest','guest',''):
            assert '[duet-stall]' not in run(sequence,role)
        output = run(sequence+'27 S 749\n27.03 S 742\n27.09 S 742\n27.25 S 742\n')
        assert output.count('probe armed')==1 and output.count('injected confirmed')==1
        assert '20.680 7' in output and '27.250 7' in output and 'skips 2' in output
        cancelled = run('20 S 756\n20.03 S 749\n20.06 S 749\n20.08 H 7\n20.66 S 749\n'
                        '27 S 749\n27.03 S 742\n27.18 S 742\n27.65 S 742\n27.68 S 742\n')
        assert 'injected credit' in cancelled and 'injected confirmed attempt 2' in cancelled
        assert cancelled.count('[field-loss] sent') == 1
        changed = run('20 S 756\n20.03 S 749\n20.06 S 749\n20.09 S 748\n20.40 S 748\n')
        assert 'injected changed' in changed and '20.400 8' in changed
        cap = ''.join(f'{t} S 756\n{t+.03} S 749\n{t+.07} S 749\n{t+.09} H 7\n'
                      for t in range(20,110,6))
        assert run(cap).count('probe armed')==12
        return dict(simulated=True,flag_and_role_gates=True,normal_guards=True,
                    skipped=2,confirmed=7,late_credit_cancelled=True,changed_hp_cancelled=True,
                    retried=True,native_distinguished=True,stop_after_success=True,attempt_cap=12)


if __name__=='__main__':
    print(json.dumps(replay(),indent=2))
