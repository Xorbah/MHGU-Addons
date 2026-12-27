"""Test-host-only transform for an already integrated combat.h. No installation."""
import json
from pathlib import PureWindowsPath


_PROBE = r'''
/* Duet diagnostic. Under loss_lock. Every actor read, validity check, hit
   callback and packet path stays live. Only unchanged ledger reads may skip. */
static struct {
    unsigned starts,skips,stage;
    double began;
    int pending;
    bool done;
} duet;
static void duet_log(const char *event,const char *source,double now,unsigned hp,int amount){
    if(trace)host->log("[duet-stall] %s %s attempt %u skips %u time %.6f actor %08x info %08x id %u hp %u pending %d amount %d elapsed %.6f\n",
        source,event,duet.starts,duet.skips,now,ledger.actor,ledger.info,ledger.id,
        hp,duet.pending,amount,now-duet.began);
}
static void duet_cancel(const char *why,double now){
    if(!duet.stage)return;
    duet_log(why,duet.skips?"injected":"native",now,ledger.hp,0);
    duet.stage=0;
}
static bool duet_enabled(void){
    const char *role=getenv("MHGU_FIELD_LOCAL");
    if(!trace || !role || strcmp(role,"test-host"))return false;
    @FLAG@
}
static int duet_read(uint32_t en,uint32_t info,unsigned id,unsigned hp,double now){
    bool same=en==ledger.actor && info==ledger.info && id==ledger.id && hp && hp==ledger.hp;
    int pending=ledger.count==1?ledger.events[0].amount:0;
    double gap=now-ledger.sampled;
    bool waiting=loss_awaiting_repeat(&ledger);
    if(duet.stage==1){
        if(!same || pending!=duet.pending || gap<0.)duet_cancel("changed",now);
        else if(gap<.60){
            if(++duet.skips==1)duet_log("withheld","injected",now,hp,0);
            return 0;
        }
    }
    bool injected=duet.stage && duet.skips;
    const char *source=injected?"injected":"native";
    bool interrupted=!waiting && pending>0 && gap>loss_window;
    if(interrupted && !duet.stage){
        duet.skips=0;duet.pending=pending;duet.began=ledger.sampled;
    }
    int amount=settled_loss_sample(&ledger,en,info,id,hp,now);
    if(interrupted){
        duet.stage=loss_awaiting_repeat(&ledger)?2:0;
        duet_log(duet.stage?"resumed":"rejected",source,now,hp,amount);
    }else if(waiting && !loss_awaiting_repeat(&ledger)){
        bool paid=same && amount>0 && amount==pending;
        duet_log(paid?"confirmed":"rejected",source,now,hp,amount);
        if(paid && injected)duet.done=true;
        duet.stage=0;
    }
    if(!duet.stage && !duet.done && duet.starts<12 && hp && !amount &&
       ledger.count==1 && ledger.events[0].amount>0 && ledger.events[0].at==now &&
       (!duet.starts || now-duet.began>=5.) && duet_enabled()){
        ++duet.starts;duet.skips=0;duet.stage=1;
        duet.began=now;duet.pending=ledger.events[0].amount;
        duet_log("armed","probe",now,hp,0);
    }
    return amount;
}
'''


def instrument(combat: str, flag=None) -> str:
    """Return a diagnostic source string. Optional local flag is checked at arming."""
    gate = 'return true;'
    if flag is not None:
        p = PureWindowsPath(flag)
        if not p.is_absolute() or len(p.drive) != 2 or '..' in p.parts:
            raise ValueError('The enable flag must be an absolute local Windows path')
        path = json.dumps(p.as_posix())
        gate = (f'DWORD attr=GetFileAttributesW(L{path});\n'
                '    return attr!=INVALID_FILE_ATTRIBUTES && !(attr&FILE_ATTRIBUTE_DIRECTORY);')
    if '[duet-stall]' in combat:
        raise ValueError('Probe already present')
    lock = 'static SRWLOCK loss_lock=SRWLOCK_INIT;'
    credit = '    settled_loss_credit(&ledger,n.target,info,id,n.amount,n.start);'
    reset = 'else if(ledger.actor==en || matches>1)ledger=(LossLedger){0};'
    edits = [
        (lock, lock+'\n'+_PROBE.replace('@FLAG@',gate)),
        (credit, '    if(ledger.actor==n.target && ledger.info==info && ledger.id==id)\n'
                 '        duet_cancel("credit",n.start);\n'+credit),
        ('if(valid)amount=settled_loss_sample(&ledger,en,info,id,hp,now);',
         'if(valid)amount=duet_read(en,info,id,hp,now);'),
        (reset, 'else if(ledger.actor==en || matches>1){\n'
                '        if(duet.stage)duet_cancel("invalid",clock_rate?seconds():0.);\n'
                '        ledger=(LossLedger){0};\n    }'),
    ]
    for old, new in edits:
        if combat.count(old) != 1:
            raise ValueError(f'Expected one occurrence of {old}')
        combat = combat.replace(old,new)
    return combat
