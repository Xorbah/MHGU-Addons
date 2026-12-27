/* Standalone replay. Neither ledger writes game state or sends receipts. */
#ifdef NDEBUG
#error Assertions are required
#endif
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "loss.h"
#include "stall_credit.h"

enum { A=41, I=42, ID=17 };
static int sample(LossLedger *l,double t,unsigned hp){
    return settled_loss_sample(l,A,I,ID,hp,t);
}
static void hit(LossLedger *l,double t,int amount){
    settled_loss_credit(l,A,I,ID,amount,t);
}
static LossLedger pending(void){
    LossLedger l={0};
    assert(!sample(&l,1.,756) && !sample(&l,1.025,749) && !sample(&l,1.1,749));
    assert(l.count==1 && l.events[0].amount==7);
    return l;
}
static void guards(void){
    LossLedger l=pending();
    assert(!sample(&l,2.6,749) && loss_awaiting_repeat(&l));
    assert(!sample(&l,2.6,749) && sample(&l,2.64,749)==7 && !sample(&l,2.94,749));
    /* Only one short interruption, no changes of identity, HP, or clock. */
    for(int k=0;k<10;k++){
        l=pending();
        assert(!settled_loss_sample(&l,k==0?0:k==1?A+1:A,k==2?0:k==3?I+1:I,
                                   k==4?ID+1:k==5?10000:ID,k==6?748:k==7?750:749,
                                   k==8?3.101:k==9?.9:2.6));
        unsigned resumed=k==7?750:749;
        assert(!sample(&l,3.2,resumed) && !sample(&l,3.5,resumed));
    }
    l=pending();assert(!sample(&l,2.6,749) && !sample(&l,3.2,749) && !sample(&l,3.3,749));
    l=pending();assert(!sample(&l,2.6,749) && !sample(&l,2.7,747) && sample(&l,2.91,747)==2);
    l=pending();assert(!sample(&l,2.6,749) && !settled_loss_sample(&l,A+1,I,ID,749,2.8));
    l=pending();assert(!sample(&l,2.6,749) && !sample(&l,2.5,749) && !sample(&l,2.8,749));
    l=pending();assert(!sample(&l,1.14,747) && !sample(&l,2.6,747) && !sample(&l,2.8,747));
    l=(LossLedger){0};assert(!sample(&l,1.,749) && !sample(&l,2.6,749) && !sample(&l,2.8,749));
    l=(LossLedger){0};assert(!sample(&l,1.,7) && !sample(&l,1.1,0) && !sample(&l,2.6,0) && !sample(&l,2.8,0));
    /* No double credit before, during or after a stall. Ordinary late credits
       and unmatched negative expiry retain the old policy. */
    l=pending();hit(&l,1.14,7);assert(!sample(&l,2.6,749) && !sample(&l,2.8,749));
    l=pending();hit(&l,1.14,4);assert(!sample(&l,2.6,749) && sample(&l,2.8,749)==3);
    l=pending();hit(&l,2.59,7);assert(!sample(&l,2.6,749) && !sample(&l,2.8,749));
    l=pending();assert(!sample(&l,2.6,749));hit(&l,2.62,3);
    assert(!sample(&l,2.64,746) && !sample(&l,2.9,746));
    l=pending();assert(sample(&l,1.31,749)==7);
    hit(&l,1.32,1);assert(!sample(&l,1.6,749) && !sample(&l,1.9,748) && sample(&l,2.1,748)==1);
    l=(LossLedger){0};assert(!sample(&l,1.,1255));hit(&l,1.046,1);
    assert(!sample(&l,1.445,1254) && !sample(&l,1.684,1254));
}

int main(void){
    guards();
    LossLedger old={0},current={0};
    double t;
    char kind;
    unsigned n;
    while(scanf("%lf %c %u",&t,&kind,&n)==3){
        if(kind=='H'){
            loss_credit(&old,A,I,ID,(int)n,t);
            hit(&current,t,(int)n);
        }else{
            assert(kind=='S');
            int a=loss_sample(&old,A,I,ID,n,t), b=sample(&current,t,n);
            if(a || b)printf("%.6f %d %d\n",t,a,b);
        }
    }
    assert(feof(stdin));
    return 0;
}
