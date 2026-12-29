"""Synthetic clocks, HP reads and receipts. No hunt log or game required."""
import json
import unittest
from alder_terminal import KEYS, sha, verify_bytes

def fixture(split=True):
    frames=[[10,20],[11,21],[12,22]]
    health=[[1,1],[0,1] if split else [1,1],[0,0]]
    files={}
    for i in (0,1):
        log=[]
        def add(ms,line):log.append(f'[00:00:01.{ms:03}] '+line)
        add(10,'[replica] '+('publisher','follower')[i]+' ready')
        add(20,'[hpscale] quest 10106, 2 hunter(s): monster 0')
        def read(j):
            ms=100+j*100+i
            add(ms,f'[control] frame {frames[j][i]}')
            for k,(address,value) in enumerate([(1,0),(2,1),(3,20),(0x2040,0),(0x3054,1),
                                (0x5360,health[j][i]),(0x9420,1-i),(0x93e0,0)]):
                add(ms,f'[peek] {address:08x}: {value:08x}')
        read(0)
        if not split:read(1)
        offset=0 if split else 100
        track=('[field-track] sent ','[field-track] used ')[i]
        add(offset+110+i,track+'50 hp 1 pos 1 2 3'+(' native 1 1 2 3' if i else ''))
        add(offset+120+i,'[field-hit] '+('sent','received')[i]+' 1 amount 1')
        add(offset+140+i,track+'51 hp 0 pos 1 2 3'+(' native 1 1 2 3' if i else ''))
        if split:read(1)
        read(2)
        add(800,'[exit] code 0 (closed normally)')
        files[KEYS[i]]=('\n'.join(log)+'\n').encode()
    header=','.join(f'{seat}_{k}'for seat in ('host','guest')for k in
                      ('time','interval','frame','runs','room','monsterRoom','monsterHP'))
    obs=[header];acts=['host_time,host_frame,guest_time,guest_frame']
    for j in range(3):
        obs.append(','.join(f'1.{j+1},0.020,{frames[j][i]},{1-i},1,1,{health[j][i]}'for i in (0,1)))
        acts.append(','.join(f'1.{j+1},{frames[j][i]}'for i in (0,1)))
    files[KEYS[2]]=('\n'.join(obs)+'\n').encode();files[KEYS[3]]=('\n'.join(acts)+'\n').encode()
    report=dict(missing=[],identity=dict(matches=True),status='original status unchanged',
        native_actor_samples=dict(rows=3,valid_rows=3,invalid_rows=0,role_changes=[],
        split_zero_rows=int(split),first_split={'hp':[0,1],'frames':frames[1]} if split else None,
        first_joint_zero={'frames':frames[2]},positive_after_zero=False),
        receipts=dict(owner_events=1,received=1,owner_sequence_complete=True,missing=[],wrong=[],
            recaps=[],marker_conflicts=[],damage=1,guest_total=1,end=0,marker_end=0,reconciled=False),
        quest=dict(both_clean_exits=True,quest_clear_supported=False,native_kill=True),
        terminal=dict(first_owner_zero=dict(serial=51,time=f'[00:00:01.{offset+140}]',line=14 if split else 23),
            last_before_zero=dict(seq=1,kind='hit',amount=1,time=f'[00:00:01.{offset+120}]',line=13 if split else 22),
            post_zero_neutral=[],post_zero_owner_hits=[],owner_positive_after_zero=False))
    return report,files

def pin(doc,files):
    doc['snapshots']={k:dict(bytes_read=len(v),sha256=sha(v),partial_final_line=False)for k,v in files.items()}
    return json.dumps(doc).encode()

class TerminalTest(unittest.TestCase):
    def test_delayed_and_same_poll(self):
        for split in (True,False):
            doc,files=fixture(split)
            out=verify_bytes(pin(doc,files),files)
            self.assertEqual(out['classification'],'one_owner_first_split' if split else 'same_zero_poll')
            self.assertEqual(out['poll_midpoint_delta_ms'],100 if split else 0)
            self.assertFalse(out['original_quest']);self.assertFalse(out['original_reconciled'])

    def test_original_pins(self):
        for k in KEYS:
            doc,files=fixture()
            manifest=pin(doc,files);files[k]+=b'\n'
            with self.assertRaisesRegex(ValueError,'snapshot mismatch'):verify_bytes(manifest,files)

    def test_rejections_even_with_updated_synthetic_pins(self):
        for idx,old,new in (
            (0,'publisher ready','follower ready'),(1,'received 1 amount 1','received 2 amount 1'),
            (1,'received 1 amount 1','received 1 amount 2'),(0,'code 0','code 1'),
            (1,'code 0','code 2'),(1,'used 51 hp 0','used 52 hp 0'),
            (1,'used 51 hp 0 pos 1','used 51 hp 0 pos 9'),
            (1,'01.121] [field-hit]','01.199] [field-hit]'),
            (0,'00009420: 00000001','00009420: 00000000'),
            (1,'00005360: 00000000','00005360: 00000001'),
            (2,'0.020,11,1','0.020,11,0'),(2,'0.020,21,0,1,1,1','0.020,21,0,1,1,2'),
            (2,'0.020,22,0,1,1,0','0.020,22,0,1,1,1'),
            (2,'0.020,12,1,1,1,0','0.020,12,1,1,1,1'),
            (2,'0.020,22','0.300,22'),(1,'01.301]','01.501]'),
            (3,'1.2,11,1.2,21','1.2,11,1.2,22')):
            with self.subTest(old=old,new=new):
                doc,files=fixture();k=KEYS[idx];self.assertIn(old.encode(),files[k])
                files[k]=files[k].replace(old.encode(),new.encode())
                with self.assertRaises(ValueError):verify_bytes(pin(doc,files),files)

if __name__=='__main__':unittest.main()
