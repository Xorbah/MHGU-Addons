"""Add one-HP settlement to the paired 10106 owner. No change to native calls."""


def integrate(source):
    if 'birch_floor.h' in source:
        raise ValueError('Repeated Birch settlement')

    def edit(old,new):
        nonlocal source
        if source.count(old)!=1:
            raise ValueError('Unexpected damage observer: '+old[:68])
        source=source.replace(old,new)

    at='static void local_close(void){'
    edit(at,'static void birch_reset(void);\n'+at+'birch_reset();')
    at='static SRWLOCK pose_lock=SRWLOCK_INIT;'
    edit(at,'#include "birch_floor.h"\n'+at)
    at='        local_publish(en,info);'
    edit(at,'        birch_resolve(en,info);\n'+at)
    at='static void emit_hit(uint32_t en,uint32_t status,int amount,int tone,const char *kind){'
    edit(at,at[:-2]+',BirchTicket before){')
    at='    if(confirmed){record_number(n,status,id);'
    edit(at,'    if(confirmed && birch_stage(before,n,status,id,kind,center))return;\n'+at)
    at='    bool dead=terminal_before(en,info);'
    edit(at,at+'\n    BirchTicket ticket=birch_before(en,info);')
    edit('shot?"projectile":"melee");','shot?"projectile":"melee",ticket);')
    edit('bool dead;} Pending;', 'bool dead; BirchTicket ticket;} Pending;')
    at='    if(pending_report)p.dead=terminal_before(p.en,p.info);'
    edit(at,at+'\n    if(pending_report)p.ticket=birch_before(p.en,p.info);')
    at='    observe_loss(p.en,p.info,pending_report!=NULL);'
    edit(at,'    birch_resolve(p.en,p.info);\n'+at)
    edit('emit_hit(p->en,p->info,amount,1,"report");','emit_hit(p->en,p->info,amount,1,"report",p->ticket);')
    at='    bool dead=valid&&terminal_before(en,info);'
    edit(at,at+'\n    BirchTicket ticket=valid?birch_before(en,info):(BirchTicket){0};')
    edit('emit_hit(en,info,amount,2,"blast");','emit_hit(en,info,amount,2,"blast",ticket);')
    return source
