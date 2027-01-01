// SPDX-License-Identifier: GPL-3.0-or-later
#include <assert.h>
#include <stdio.h>
#include "shot_link.h"
static void test_emergency(void){
    Source s={0};
    ShotMessage m={.magic=SHOT_MAGIC,.quest=10101,.session=77,.slot=1,.family=5,
                   .sequence=1,.kind=LINK_STATE,.shot=1,.power={95,32,0}};
    for(unsigned n=90;n<100;n++){
        m.power.motion=n;
        assert(message_ok(&m)==(n==95));
    }
    m.power=(ShotPower){95,22,0};assert(!message_ok(&m));
    m.power=(ShotPower){95,32,1};assert(!message_ok(&m));
    m.power=(ShotPower){95,32,0};
    assert(accept_message(&s,&m,0,10101,0x1234,5,1,10));
    assert(shot_entry(&s,1)->power.motion==95);
    assert(!accept_message(&s,&m,0,10101,0x1234,5,1,11));
    m.sequence++;m.kind=LINK_CONTACT;m.target=62;m.idle=1;
    assert(accept_message(&s,&m,0,10101,0x1234,5,1,12));
    puts("PASS: Emergency Release, invalid combinations and replay");
}
static void test_queue(void){
    Source s={0};
    ShotMessage m={.magic=SHOT_MAGIC,.quest=10101,.session=77,.slot=1,.family=5,
                   .sequence=1,.kind=LINK_STATE,.shot=2,.power={132,32,0}};
#define enqueue(n,t) accept_message(&s,&m,0,10101,0x1234,5,n,t)
    assert(enqueue(3,0));
    RemoteShot *old=shot_entry(&s,2);
    old->confirmed=old->consumed=true;
    unsigned nums[]={6,9,10}, counts[]={3,5,6};
    unsigned promoted=0;
    for(unsigned j=0;j<3;j++){
        if(j==2){
            observe_source(&s,1,10101,0x1234,5,6,125);
            RemoteShot *r=promote_shot(&s,&s.pending[6],125);
            assert(r==old && r->number==6 && r->power.motion==132 && !r->consumed);
            assert(!admit_flash(r,63) && admit_flash(r,62) && !admit_flash(r,62));
            promoted++;
        }else assert(old->number==2 && old->consumed);
        m.shot=nums[j];m.sequence++;m.kind=LINK_STATE;m.target=0;
        assert(enqueue(counts[j],105+j*10));
        m.kind=LINK_CONTACT;m.sequence++;m.target=62;
        assert(enqueue(counts[j],110+j*10));
        assert(!enqueue(counts[j],110+j*10));
        m.sequence++;m.target=63;
        assert(enqueue(counts[j],111+j*10));
        m.sequence++;m.power.motion=200;
        assert(!enqueue(counts[j],112+j*10));
        m.power.motion=132;
    }
    assert(old->number==6 && old->consumed);
    m.kind=LINK_STATE;m.target=0;
    for(unsigned now=1000;now<=50000;now+=1000){
        unsigned count=now<40000?6:now<46000?7:now<50000?9:10;
        m.sequence++;
        assert(enqueue(count,now));
        for(unsigned j=0;j<3;j++){
            PendingShot *p=&s.pending[nums[j]%LINK_AHEAD];
            bool ready=p->number && nums[j]<=count;
            RemoteShot *r=promote_shot(&s,p,now);
            assert((r!=NULL)==ready);
            if(r){
                assert(r->number==nums[j] && r->power.motion==132);
                assert(!admit_flash(r,63) && admit_flash(r,62) && !admit_flash(r,62));
                assert(!promote_shot(&s,p,now));
                promoted++;
            }
        }
    }
    assert(promoted==3 && old->number==10 && old->consumed);
    m.sequence++;m.shot=10+LINK_AHEAD+1;
    assert(!enqueue(10,50001));
    m.shot--;
    assert(enqueue(10,50002));
    PendingShot *p=&s.pending[m.shot%LINK_AHEAD];
    for(unsigned t=51002;t<=50002+LINK_WAIT;t+=1000){
        m.sequence++;assert(enqueue(10,t));
        assert(!promote_shot(&s,p,t));
        assert(!!p->number==(t<50002+LINK_WAIT));
    }
    // A repeated heartbeat in the live hunt re-queued an expired shot.
    m.sequence++;
    assert(!enqueue(10,125003) && !p->number && recent(&s,125003));
    Source expired=s;
    m.sequence++;m.kind=LINK_CONTACT;
    assert(!enqueue(m.shot,125004) && old->number==10 && old->consumed);
    s=expired;m.kind=LINK_STATE;m.target=0;
    m.sequence++;m.shot=11;
    assert(enqueue(10,126000));
    Source saved=s;
    for(int j=0;j<6;j++){
        s=saved;
        observe_source(&s,1+(j==0),10101+(j==1),0x1234+(j==2),5+(j==3),10-(j==4),126000+(j==5?LINK_TTL:1));
        assert(!s.pending[11%LINK_AHEAD].number);
    }
    s=saved;m.session++;m.sequence=1;
    assert(!enqueue(10,126001));
    m.shot=10;
    assert(enqueue(10,130000) && !s.pending[11%LINK_AHEAD].number);
    puts("PASS: bounded queue, contacts 6/9/10, repeated state, conflicting target/power, expiry, slot reuse and disconnect");
#undef enqueue
}
static void test_parties(unsigned size){
    Source views[4][4]={0};
    unsigned native[4][4]={0},matched=0,missing=0,contacts=0;
    assert(plant_key(1,2,3,4)!=plant_key(1,2,3,5));
    assert(!plant_key(NAN,2,3,4));
    for(unsigned n=1;n<=96;n++){
        for(unsigned owner=0;owner<size;owner++){
            uint64_t now=n*1000;
            uint32_t key=plant_key(10*n,20,80,1);
            ShotMessage m={.magic=SHOT_MAGIC,.quest=10101,.session=77+owner,.slot=owner,.family=5,
                           .sequence=n*4,.kind=LINK_STATE,.shot=n,.power={132+n,32,0},.target=key};
            for(unsigned i=0;i<size;i++){
                if(i==owner)continue;
                Source *s=&views[i][owner];unsigned *count=&native[i][owner];
#define deliver(t) accept_message(s,&m,i,10101,0x1234+owner,5,*count,now+t)
                m.kind=LINK_STATE;m.target=key;m.sequence=n*4;
                assert(deliver(0) && !deliver(1));
                m.sequence++;m.kind=LINK_CONTACT;m.target=62;
                if(n%2)assert(deliver(2));
                if((n+i+owner)%7==0){missing++;continue;}
                ++*count;
                observe_source(s,owner,10101,0x1234+owner,5,*count,now+3);
                RemoteShot *a=shot_entry(s,*count);
                a->plant=key^1u;
                assert(!bind_plant(s,now+4));
                a->plant=key;
                assert(bind_plant(s,now+5)==a && a->owner==n && a->power.motion==132+n);
                matched++;
                if(!(n%2))assert(deliver(6));
                assert(!admit_flash(a,63) && admit_flash(a,62));
                contacts++;
                m.sequence++;
                assert(deliver(7) && !admit_flash(a,62) && !bind_plant(s,now+8));
                if(n>1 && (n-1+i+owner)%7==0){
                    m.sequence++;m.shot=n-1;m.power.motion--;
                    assert(!deliver(9));
                    m.shot=n;m.power.motion++;
                }
#undef deliver
            }
        }
    }
    assert(matched+missing==96*size*(size-1) && contacts==matched);
    printf("PASS: %u hunters, %u bound, %u intentionally missing, %u single effects\n",size,matched,missing,contacts);
}
// The host had already released shots 5-8 before the observer played 5.
// Exercise the observed delays with live heartbeats and with a silent peer.
static void test_native_tail(void){
    const struct { uint32_t key,queued,launched,motion; PlantOrigin pose; } trial[]={
        {880132963,1814964625,1815061125,132,{-977.290405f,-2645.46387f,8556,5,1}},
        {2942454342u,1814974437,1815103468,165,{-1843.86072f,-3026.28003f,364,5,1}},
        {3775160028u,1814981093,1815113078,165,{-1838.77649f,-2880.64502f,364,5,1}},
        {2102403342,1814988156,1815122656,132,{-1776.95300f,-2814.10864f,8556,5,1}}
    };
    Source s={.keyed=true,.session=27,.actor=21,.quest=10106,.family=37,
              .count=4,.cursor=4,.bound=4,.latest=8};
    for(unsigned j=0;j<4;j++){
        assert(origin_ok(trial[j].pose,trial[j].key));
        s.pending[5+j]=(PendingShot){.number=5+j,.plant=trial[j].key,.origin=trial[j].pose,
            .queued=trial[j].queued,.power={trial[j].motion,32,0},.confirmed=j<2};
    }
    for(unsigned j=0;j<4;j++){
        unsigned n=5+j;
        uint64_t now=trial[j].launched;
        s.seen=now;
        PendingShot *p=&s.pending[n];
        assert(!promote_shot(&s,p,now) && p->number==n);
        RemoteShot *a=shot_entry(&s,++s.count);
        a->plant=p->plant;a->launched_at=now;a->origin=p->origin;
        for(unsigned k=0;k<9;k++){
            Source bad=s;
            RemoteShot *b=shot_entry(&bad,n);
            switch(k){
                case 0: b->origin.x+=.01f;break;
                case 1: b->origin.yaw++;break;
                case 2: b->origin.area++;break;
                case 3: b->launched_at-=1200;break;
                case 4: bad.pending[n].queued=now-LINK_NATIVE_WAIT;break;
                case 5: bad.pending[n].origin.version=0;break;
                case 6: bad.seen=now-LINK_TTL;break;
                case 7: bad.bound--;break;
                case 8: observe_source(&bad,0,10106,22,37,n,now);break;
            }
            assert(!bind_plant(&bad,now));
        }
        assert(bind_plant(&s,now)==a && a->owner==n && a->power.motion==trial[j].motion);
        assert(admit_flash(a,0)==(j<2) && !admit_flash(a,0));
        assert(!bind_plant(&s,now));
    }
    puts("PASS: four late native launches with a live source, two single effects, stale peers rejected");
}
static void test_aim(void){
    Source s={0};
    ShotMessage m={.magic=SHOT_MAGIC,.quest=10101,.session=77,.slot=1,.family=5,
                   .sequence=1,.kind=LINK_STATE};
    PlantOrigin start={24,-50,65000,1,1};
#define receive_turn(now) accept_message(&s,&m,0,10101,0x1234,5,0,now)
    assert(receive_turn(100));
    m.kind=LINK_AIM;m.shot=1;m.sequence++;m.target=0;
    memcpy(&m.power,&start,sizeof start);
    assert(receive_turn(120) && s.aim.turn==-6372 && !s.aim.final);
    assert(!receive_turn(125));
    m.sequence++;m.target=12745;assert(!receive_turn(130));
    m.target=12744;m.shot=2;assert(!receive_turn(140));
    m.shot=1;m.idle=1;assert(receive_turn(150) && s.aim.turn==6372 && s.aim.final);
    m.sequence++;assert(!receive_turn(160));
    assert(s.seen==100 && !s.latest && !s.cursor && !s.pending[1].number && !s.ring[0].number);
    m.kind=LINK_STATE;m.idle=0;m.power=(ShotPower){165,32,0};
    m.target=plant_key(start.x,start.z,start.yaw,start.area);
    assert(receive_turn(170) && s.pending[1].number==1 && !s.pending[1].confirmed);
    m.kind=LINK_AIM;m.target=6372;m.sequence++;
    memcpy(&m.power,&start,sizeof start);
    assert(!receive_turn(180));
    m.shot++;m.session++;assert(!receive_turn(190));
    m.session--;assert(!receive_turn(170+LINK_TTL));
    start.x=NAN;memcpy(&m.power,&start,sizeof start);assert(!message_ok(&m));
#undef receive_turn
    puts("PASS: signed aim limits, replay, future and late angles, session, expiry and isolated shot queue");
}
static void test_world(void){
    // A point is presentation only. It cannot create/confirm a release,
    // consume another target, or displace a previously accepted point.
    Source s={0};
    ShotMessage m={.magic=SHOT_MAGIC,.quest=10101,.session=7,.slot=1,.family=5,
        .shot=1,.sequence=1,.kind=LINK_WORLD,.target=62|(85u<<14),.idle=4};
    const float xyz[3]={303.12345f,85.67891f,-125.54321f};
    memcpy(&m.power,xyz,12);
#define rx() accept_message(&s,&m,0,10101,0x1234,5,0,1000)
    assert(message_ok(&m) && !rx());
    ShotMessage packet=m;
    m.kind=LINK_STATE;m.idle=0;m.target=456;m.power=(ShotPower){165,32,0};
    assert(rx());m=packet;m.sequence=2;assert(!rx());
    m.kind=LINK_CONTACT;m.target=62;m.idle=1;m.power=(ShotPower){165,32,0};
    assert(rx());
    m=packet;m.sequence=3;
    m.power.motion=0x7fc00000;assert(!rx());
    m=packet;m.sequence=3;m.target|=15u<<28;assert(!rx());
    m=packet;m.sequence=3;m.idle=255;assert(!rx());
    m=packet;m.sequence=3;m.target++;assert(!rx());
    m=packet;m.sequence=3;assert(rx());
    assert(s.pending[1].placement.exact && !memcmp(s.pending[1].placement.world,xyz,12));
    m.sequence++;m.power.motion=0;assert(!rx());
    assert(!memcmp(s.pending[1].placement.world,xyz,12));
    puts("PASS: exact world contact, wrong identity, nonfinite, duplicate and unconfirmed coordinates");
#undef rx
}
int main(void){
    test_world();
    test_aim();
    test_native_tail();
    test_parties(3);test_parties(4);
    test_emergency();
    test_queue();
    Source s={0};
    ShotMessage m={.magic=SHOT_MAGIC,.quest=10101,.session=77,.slot=1,.family=5,
                   .sequence=1,.kind=LINK_STATE,.shot=6,.power={132,32,0}};
#define accept(now) accept_message(&s,&m,0,10101,0x1234,5,6,now)
    assert(!accept_message(&s,&m,1,10101,0x1234,5,6,100));
    assert(!accept_message(&s,&m,0,10102,0x1234,5,6,100));
    assert(!accept_message(&s,&m,0,10101,0,5,6,100));
    assert(!accept_message(&s,&m,0,10101,0x1234,3,6,100));
    assert(!accept_message(&s,&m,0,10101,0x1234,5,10,100));
    assert(accept(100));
    assert(!accept(110));
    RemoteShot *a=shot_entry(&s,6);
    assert(a->power.motion==132 && !admit_flash(a,62));
    m.kind=LINK_CONTACT;m.sequence++;m.target=62;
    assert(accept(120));
    assert(!admit_flash(a,61) && admit_flash(a,62) && !admit_flash(a,62));
    m.sequence++;
    assert(accept(130) && !admit_flash(a,62));
    m.kind=LINK_STATE;m.sequence++;m.idle=1;m.target=0;
    assert(accept(140));
    assert(!needs_idle(&s,6,2,16,12,150));
    assert(!needs_idle(&s,6,0,16,12,160));
    assert(!needs_idle(&s,6,0,16,12,459));
    assert(needs_idle(&s,6,0,16,12,460));
    assert(!needs_idle(&s,6,0,16,12,900));
    assert(!needs_idle(&s,7,0,16,12,950));
    m.sequence++;m.power.motion=315;
    assert(!accept(500));
    m.shot=7;m.power.motion=316;
    assert(!accept(520));
    m.power=(ShotPower){195,22,1};
    assert(accept(550));
    m.session=101;m.sequence=1;
    assert(!accept(560) && !recent(&s,4050) && accept(4051));
    assert(shot_entry(&s,10)->power.motion==0 && !shot_entry(&s,10)->confirmed);
    assert(!needs_idle(&s,7,0,64,1,4200));
    assert(!needs_idle(&s,7,0,16,12,8000));
    puts("PASS: release, replay, stale shot, slot, quest, actor, gear, bounds, contact, recovery and session checks");
}
