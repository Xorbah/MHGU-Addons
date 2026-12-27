/* Exercise the exact reconciliation code against a saved owner/guest pair. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "receipt.h"

static Receipt blank(uint32_t epoch){
    return (Receipt){.tag=RECEIPT_TAG,.epoch=epoch,.id=77,.area=1};
}
int main(void){
    ReceiptCursor c={0};
    Receipt r=blank(1);
    Recap card={0};
    assert(sizeof r==44);
    assert(!settle(&c,&r,1.,&card));
    unsigned seq,amount,seen,recaps=0,missing=0,total=0;
    while(scanf("%u %u %u",&seq,&amount,&seen)==3){
        assert(seq==r.seq+1);
        receipt_add(&r,amount);
        if(!seen){missing++;total+=amount;continue;}
        mark_shown(&c,1,seq,amount);
        assert(!settle(&c,&r,seq+1.,&card));
        if(settle(&c,&r,seq+1.51,&card)){
            recaps++;
            assert(card.detail==4 && card.count==4 && card.total==10);
            assert(card.values[0]==1 && card.values[1]==4 && card.values[2]==1 && card.values[3]==4);
            for(unsigned i=46;i<=49;i++)assert(already_shown(&c,1,i));
            assert(!settle(&c,&r,seq+1.8,&card));
        }
    }
    assert(feof(stdin) && r.seq==73 && r.total==215 && recaps==1 && missing==4 && total==10);
    printf("73 events, 69 live labels, one recap for 1 + 4 + 1 + 4 = 10, 215 damage accounted for\n");
    receipt_add(&r,7);
    assert(!settle(&c,&r,75.,&card));
    mark_shown(&c,1,74,7); /* a late packet in the grace period */
    assert(!settle(&c,&r,75.6,&card) && c.paid.seq==74);
    Receipt old=r;
    for(int i=0;i<23;i++)receipt_add(&r,4);
    assert(!settle(&c,&r,88.,&card) && settle(&c,&r,88.6,&card));
    assert(card.count==23 && card.total==92 && !card.detail);
    assert(!settle(&c,&old,89.,&card) && c.paid.seq==97);
    r=blank(2);receipt_add(&r,7);
    assert(!settle(&c,&r,90.,&card) && c.paid.seq==1);
    r.total=0;assert(!receipt_valid(&r));r.total=7;
    r.amount[1]=44;assert(!receipt_valid(&r));r.amount[1]=0;
    r.area=2;assert(!receipt_valid(&r));r.area=1;
    r.reserved=1;assert(!receipt_valid(&r));r.reserved=0;
    receipt_add(&r,9);
    assert(!settle(&c,&r,138.,&card) && !settle(&c,&r,139.,&card));
    puts("Delayed packets, repeated snapshots, long gaps, invalid data and new hunts passed");
}
