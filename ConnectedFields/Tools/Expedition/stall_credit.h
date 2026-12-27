/* Include after loss.h. Only the already validated, single-target owner
   observer may call this. Carry one *observed* loss through a short pause,
   never a hit credit or a drop inferred from a gap. The original timestamp
   distinguishes a carried positive from ordinary unsettled events, which
   loss_sample always drains at age .18 or later. No additional global state. */
static bool loss_awaiting_repeat(const LossLedger *l){
    return l->count==1 && l->events[0].amount>0 &&
           l->sampled-l->events[0].at>loss_window;
}

static void settled_loss_credit(LossLedger *l,uint32_t actor,uint32_t info,uint32_t id,
                                int amount,double now){
    /* An accepted hit during a blind interval makes attribution ambiguous.
       Invalidate the old loss. Normal credit age and matching rules still apply. */
    if(actor && actor==l->actor && info==l->info && id==l->id && amount>0 && amount<=99999 &&
       (now-l->sampled>loss_window || loss_awaiting_repeat(l)))l->count=0;
    loss_credit(l,actor,info,id,amount,now);
}

static int settled_loss_sample(LossLedger *l,uint32_t actor,uint32_t info,uint32_t id,
                               uint32_t hp,double now){
    double gap=now-l->sampled;
    bool same=actor && info && id<10000 && hp && hp<=99999 &&
              l->actor==actor && l->info==info && l->id==id && hp==l->hp;
    if(loss_awaiting_repeat(l)){
        /* A second distinct, fresh observation is required. Never bridge
           twice. Let loss_sample handle any new drop from the resumed HP. */
        if(same && gap==0.)return 0;
        if(!same || !(gap>0. && gap<=loss_window))l->count=0;
    }else if(same && gap>loss_window && gap<=2. && l->count==1){
        LossEvent e=l->events[0];
        double age=l->sampled-e.at;
        if(e.amount>0 && (unsigned)e.amount<=99999-hp && age>=0. && age<.18){
            l->sampled=now;
            return 0;
        }
    }
    return loss_sample(l,actor,info,id,hp,now);
}
