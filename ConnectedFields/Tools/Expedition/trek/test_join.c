#ifdef NDEBUG
#undef NDEBUG
#endif
#include <assert.h>
#include <stdio.h>
#include "travel_join.h"
#include "trek_inputs.h"

static float d3(const float a[3],const float b[3]){
    return hypotf(hypotf(a[0]-b[0],a[2]-b[2]),a[1]-b[1]);
}

static int cruise(unsigned area,unsigned goal,const float pos[3],const TravelPoint *road,int n,float step){
    float p[3]={pos[0],pos[1],pos[2]},v[3],s;
    for(int k=0;k<750;k++){
        if(!travel_join(area,p,goal,v,&s))return -1;
        int l=0,r=n-1;
        while(l<r){int m=(l+r)/2;if(road[m].s<s)l=m+1;else r=m;}
        assert(s==road[l].s);
        float join[3]={road[l].x,road[l].y,road[l].z};
        float distance=d3(p,v);
        if(d3(p,join)<=step+1.f)return k;
        if(!(distance>0.f && distance<240.f))return -2;
        float t=fminf(1.f,step/distance);
        for(int j=0;j<3;j++)p[j]+=t*(v[j]-p[j]);
    }
    return -3;
}

static int failed=0;
static void check_sheet(unsigned area,unsigned goal,const TravelCell *cells,int nx,int nz,int x,int z,
                        const TravelPoint *road,int n){
    int valid=0,blocked=0,cycles=0,fail=0,worst=0;
    float v[3],s;
    for(int i=0;i<nx*nz;i++){
        const TravelCell *c=cells+i;
        float p[3]={(float)(x+100*(i%nx)),c->y4*.25f,(float)(z+100*(i/nx))};
        if(!c->next_plus_one){assert(!travel_join(area,p,goal,v,&s));continue;}
        valid++;
        assert(c->next_plus_one<=nx*nz && c->station<n);
        assert(travel_join(area,p,goal,v,&s));
        assert(road[c->station].s==s);
        assert(d3(p,v)<=160.f);
        int here=i;
        for(int j=0;j<=nx*nz;j++){
            int to=cells[here].next_plus_one-1;
            assert(to>=0 && to<nx*nz && cells[to].station==c->station);
            if(here==to)break;
            assert(j<nx*nz);here=to;
        }
        int steps=cruise(area,goal,p,road,n,22.f);
        if(steps==-1)blocked++;
        if(steps==-2)fail++;
        if(steps==-3)cycles++;
        if(steps>worst)worst=steps;
        p[1]+=100;
        assert(!travel_join(area,p,goal,v,&s));
    }
    printf("%u->%u linked %d, dynamic 22-unit steps max %d reject %d cycles %d other %d\n",
           area,goal,valid,worst,blocked,cycles,fail);
    failed+=blocked+cycles+fail;
}

#define COUNT(a) (sizeof(a)/sizeof((a)[0]))
#define CHECK(A,B,T,NX,NZ,X,Z,S) check_sheet(A,B,T,NX,NZ,X,Z,S,(int)COUNT(S))
#define SAMPLE(A,B,X,Y,Z,S) do{float p[3]={X,Y,Z},v[3],s;\
    int ok=travel_join(A,p,B,v,&s);\
    printf("sample %u->%u (%.2f,%.2f,%.2f) join %d",A,B,p[0],p[1],p[2],ok);\
    if(ok)printf(" (%.2f,%.2f,%.2f) station %.2f steps %d",v[0],v[1],v[2],s,\
        cruise(A,B,p,S,(int)COUNT(S),22.f));puts("");}while(0)
int main(void){
    CHECK(5,2,approach_5_52,108,99,28500,-19800,travel_52);
    SAMPLE(5,2,30546.54f,825.17f,-14489.94f,travel_52);
    SAMPLE(5,2,30623.84f,818.37f,-14062.58f,travel_52);
    SAMPLE(1,2,2721.16f,-338.63f,-1104.7f,travel_21);
    SAMPLE(1,2,-357.f,-329.f,2215.f,travel_21);
    SAMPLE(1,2,-322.f,-329.f,2219.f,travel_21);
    SAMPLE(1,2,-205.f,-182.55f,5240.f,travel_21);
    SAMPLE(1,2,-372.f,-153.f,5740.f,travel_21);
    SAMPLE(5,2,30608.57f,745.09f,-17794.92f,travel_52);
    SAMPLE(5,2,36122.f,717.f,-13325.f,travel_52);
    SAMPLE(5,2,34977.f,720.f,-14474.f,travel_52);
    SAMPLE(5,2,32423.53f,816.15f,-15759.17f,travel_52);
    CHECK(4,2,approach_4_52,77,54,27000,-1000,travel_52);
    CHECK(2,5,approach_2_52,85,121,10600,-4000,travel_52);
    CHECK(2,1,approach_2_21,85,121,10600,-4000,travel_21);
    CHECK(1,2,approach_1_21,115,100,-4500,-4100,travel_21);
    for(unsigned i=0;i<COUNT(sage_start);i++){
        float aim[3],at;
        const float *start=sage_start[i]+1;
        assert(travel_join(1,start,2,aim,&at) && at==travel_21[137].s);
        assert(aim[0]==(i==2?4100.f:4300.f) && aim[2]==3500.f);
        assert(cruise(1,2,start,travel_21,(int)COUNT(travel_21),22.f)>=0);
    }
    float fall[3]={4373.11f,-298.76f,3471.57f},unused[3],where;
    assert(!travel_join(1,fall,2,unused,&where));
    for(unsigned i=0;i<COUNT(oak_start);i++){
        const float *start=oak_start[i]+1;
        float aim[3],at;
        assert(travel_join(1,start,2,aim,&at));
        assert(cruise(1,2,start,travel_21,(int)COUNT(travel_21),22.f)>=0);
        float high[3]={start[0],start[1]+40.f,start[2]};
        assert(!travel_join(1,high,2,aim,&at));
        assert(!travel_join(1,start,5,aim,&at));
    }
    float wall[3]={4900.f,-227.f,3600.f},out[3],at;
    assert(!travel_join(1,wall,2,out,&at));
    wall[2]=3621.9f;
    assert(!travel_join(1,wall,2,out,&at));
    wall[2]=3622.f;
    assert(travel_join(1,wall,2,out,&at));
    assert(at==travel_21[137].s && out[0]==4850.f && out[2]==3700.f);
    float second[3]={5409.41f,-207.89f,3627.94f};
    assert(travel_join(1,second,2,out,&at));
    assert(at==travel_21[137].s && out[0]==5350.f && out[2]==3700.f);
    second[2]=3621.f;
    assert(!travel_join(1,second,2,out,&at));
    float beyond[3]={7648.f,0.f,4168.f};
    assert(!travel_join(1,beyond,2,out,&at));
    SAMPLE(5,2,32758.55f,826.70f,-12297.59f,travel_52);
    SAMPLE(5,4,32607.27f,793.70f,-12230.05f,travel_52);
    SAMPLE(5,2,30653.13f,780.92f,-13489.96f,travel_52);
    SAMPLE(5,2,30594.06f,823.21f,-14362.34f,travel_52);
    SAMPLE(4,2,27238.38f,613.01f,-823.19f,travel_52);
    SAMPLE(4,2,30683.59f,-7.33f,828.30f,travel_52);
    SAMPLE(2,1,11058.79f,80.22f,1594.58f,travel_21);
    SAMPLE(2,1,11469.42f,15.70f,1169.47f,travel_21);
    SAMPLE(2,1,14850.f,42.14f,3500.f,travel_21);
    SAMPLE(2,5,15700.f,91.86f,3500.f,travel_52);
    SAMPLE(1,2,-21.65f,-331.44f,2252.93f,travel_21);
    float v[3],s,p[3]={32758.55f,826.70f,-12297.59f};
    /* Live two-hunter escape, previously refused fourteen times. */
    float bank[3]={11272.79f,101.52f,1982.11f};
    for(unsigned goal=1;goal<=5;goal+=3){
        const TravelPoint *road=goal==1?travel_21:travel_52;
        int length=goal==1?(int)COUNT(travel_21):(int)COUNT(travel_52);
        assert(travel_join(2,bank,goal,v,&s) && v[0]==11400.f && v[2]==2000.f);
        assert(s==road[goal==1?50:381].s);
        assert(cruise(2,goal,bank,road,length,22.f)>0);
        float near[3]={11200.f,118.f,2000.f};
        assert(travel_join(2,near,goal,v,&s) && v[0]==11300.f && v[2]==2000.f);
        assert(cruise(2,goal,near,road,length,22.f)>0);
        float above[3]={bank[0],bank[1]+22.f,bank[2]};
        float below[3]={bank[0],bank[1]-22.f,bank[2]};
        assert(!travel_join(2,above,goal,v,&s) && !travel_join(2,below,goal,v,&s));
    }
    assert(travel_join(2,bank,5,v,&s) && s==travel_52[381].s);
    assert(!travel_join(2,bank,2,v,&s));
    float edge[3]={30546.54f,825.17f,-14489.94f};
    assert(travel_join(5,edge,2,v,&s) && v[0]==30600.f);
    edge[0]=30500.f;
    assert(!travel_join(5,edge,2,v,&s));
    float edge2[3]={30623.84f,818.37f,-14062.58f};
    assert(travel_join(5,edge2,2,v,&s) && v[0]==30700.f);
    edge2[1]+=19.f;
    assert(!travel_join(5,edge2,2,v,&s));
    float edge3[3]={32607.27f,793.70f,-12230.05f};
    assert(travel_join(5,edge3,2,v,&s) && s==travel_52[2].s);
    float edge4[3]={32630.f,799.f,-12300.f};
    assert(travel_join(5,edge4,2,v,&s) && s==travel_52[2].s);
    float camp[3]={-205.f,-182.55f,5240.f};
    assert(travel_join(1,camp,2,v,&s));
    camp[2]=6500.f;
    assert(!travel_join(1,camp,2,v,&s));
    float lip[3]={30608.57f,745.09f,-17794.92f};
    assert(travel_join(5,lip,2,v,&s) && v[0]==30700.f && v[2]==-17700.f);
    assert(fabsf(v[1]-739.f)<.2f && fabsf(s-travel_52[13].s)<.01f);
    lip[1]+=45.f;
    assert(!travel_join(5,lip,2,v,&s));
    float shelf[3]={27238.38f,613.01f,-823.19f};
    assert(!travel_join(4,shelf,2,v,&s));
    assert(travel_join(5,p,2,v,&s) && s==0.f);
    assert(travel_join(5,p,4,v,&s) && s==0.f);
    float four[3]={30683.59f,-7.33f,828.30f};
    assert(travel_join(4,four,2,v,&s) && s==TRAVEL_4_S);
    assert(travel_join(4,four,5,v,&s) && s==TRAVEL_4_S);
    float two[3]={15700.f,91.86f,3500.f};
    assert(travel_join(2,two,5,v,&s) && s==travel_52[COUNT(travel_52)-1].s);
    assert(travel_join(2,two,4,v,&s) && s==travel_52[COUNT(travel_52)-1].s);
    assert(travel_join(2,two,1,v,&s) && s==0.f);
    float one[3]={-21.65f,-331.44f,2252.93f};
    assert(travel_join(1,one,2,v,&s) && s==travel_21[COUNT(travel_21)-1].s);
    assert(!travel_join(5,p,1,v,&s) && !travel_join(5,p,5,v,&s));
    assert(!travel_join(1,p,2,v,&s) && !travel_join(0,p,2,v,&s));
    for(int i=0;i<3;i++){
        float w[3]={p[0],p[1],p[2]};w[i]=NAN;
        assert(!travel_join(5,w,2,v,&s));w[i]=INFINITY;
        assert(!travel_join(5,w,2,v,&s));
    }
    return failed!=0;
}
