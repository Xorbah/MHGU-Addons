/* Included after the west regression. Both use the combined policy. */
int main(int argc,char **argv){
    if(argc>1)return west_main(1,argv);
    unsigned epoch;assert(scanf("%u",&epoch)==1);
    Migration m={0};
    FlightHistory h={0};
    unsigned lifts=0,air=0,ground=0,paths=0;
    for(unsigned k=24673;k<=24806;k++){
        FieldSample p={.serial=k,.id=7};
        double now,stamp;
        float native[3],point[3];
        assert(scanf("%u %lf %f %f %f %lf %f %f %f %lf %f %f %f",&p.health,&p.time,
            p.pos,p.pos+1,p.pos+2,&now,native,native+1,native+2,&stamp,point,point+1,point+2)==13);
        flight_note(&h,epoch,11,12,p,GU_TRAVEL);
        bool path=flight_seen(&h,epoch,p,now,stamp,point);
        bool direct=now>=stamp && now-stamp<.25 && separation(point,p.pos)<320.f;
        if(path)paths++;
        if(k==24673){
            assert(area_two_launch(p.pos)==ROUTE_VALLEY && direct);
            float outside[3]={p.pos[0]+120,p.pos[1],p.pos[2]};
            float high[3]={p.pos[0],p.pos[1]+62,p.pos[2]};
            assert(!area_two_launch(outside) && !area_two_launch(high));
            Migration no={0};
            assert(!field_travel(&no,p,now,GU_TRAVEL,native,false,true) && !no.armed);
            assert(!field_travel(&no,p,now,GU_TRAVEL,native,true,false) && !no.armed);
            assert(!field_travel(&no,p,now,15362,native,true,true) && !no.armed);
        }
        bool seen=path && (m.armed || m.airborne);
        Step s={.prior=m,.p=p,.trail=h,.epoch=epoch,.action=GU_TRAVEL,.hp=p.health,.owner=true,
                .seen=seen,.now=now,.native={native[0],native[1],native[2]}};
        int move=field_travel(&m,p,now,GU_TRAVEL,native,true,direct || seen);
        s.next=m;
        assert(lift(&s)==(k==24702));
        if(k==24702){
            assert(path && !direct && !m.airborne && !move && m.rising==1);
            lift_controls(s);
            Step test=s;
            test.prior.ground.pos[2]+=35;negative("off_course",test);
            test=s;test.prior.ground.pos[0]-=90;negative("brief_run",test);
            test=s;test.native[0]+=20;negative("not_at_launch",test);
            test=s;test.prior.armed=19;test.next.armed=20;negative("early",test);
            test=s;test.trail.path[(k-3)%FLIGHT_SAMPLES].serial=0;negative("history",test);
            test=s;test.p.pos[1]=test.prior.last.pos[1]+369.51f;
            test.next.last=test.p;test.trail.path[k%FLIGHT_SAMPLES]=test.p;
            negative("unapproved_band",test);
            lifts++;
        }
        if(k>=24703 && k<24804){
            assert(move==TRAVEL_AIR && m.airborne);
            ++air;
        }
        if(k==24804 || k==24805)assert(move==TRAVEL_NONE && m.settling && m.stable==k-24803);
        if(k==24806){
            assert(move==TRAVEL_LAND && !m.airborne && m.landed);
            Migration no=s.prior;
            assert(!field_travel(&no,p,now,GU_TRAVEL,native,true,false) && !no.landed);
            no=s.prior;
            assert(!field_travel(&no,no.last,now,GU_TRAVEL,native,true,true) && no.stable==2);
            ground=k;
        }
    }
    assert(lifts==1 && air==101 && ground==24806 && paths>=101);
    printf("valley %u %u %u %u\n",lifts,air,ground,paths);
    return 0;
}
