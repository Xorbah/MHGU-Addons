/* Additive, recipe-locked Frontier records for GU's existing type-12 port. */
#include <stdint.h>
extern uintptr_t ff_main_base;
typedef uint8_t *(*Getter)(void *,unsigned,unsigned);
typedef struct { uint16_t first; uint8_t model,count,element,rarity,first_name,attribute,ailment; } Family;
typedef struct {
    uint32_t vt,index;
    uint8_t family,lv,sharpness,length;
    uint16_t attack;
    uint8_t defense;
    int8_t affinity;
    uint16_t element;
    uint8_t slots,pad;
} Level;
/* All ranks share their family effect. Native levels already carry status.
   Only elemental power varies independently on mixed-effect weapons. */
_Static_assert(sizeof(Level)==20,"Native Magnet Spike level layout");
#include "magnet_catalog.inc"

enum { FIRST_FAMILY=137, FIRST_LEVEL=4096, FAMILY_COUNT=sizeof(families)/sizeof(*families),
       LEVEL_COUNT=sizeof(levels)/sizeof(*levels) };
_Static_assert(FIRST_FAMILY+FAMILY_COUNT<=256,"GU level rows use an eight-bit family ID");
/* One stable row per populated 32-level page. Short families have no
 * additional pages. Sum of floor((count-1)/32) <= LEVEL_COUNT/32. */
_Static_assert(sizeof power_start/sizeof(*power_start)==FAMILY_COUNT,"Missing compound power offset");
static uint32_t base_rows[FAMILY_COUNT+LEVEL_COUNT/32][10],vtable[92];

int ff_ms_family(unsigned id) { unsigned idx=(id&255)-FIRST_FAMILY;
    return idx<FAMILY_COUNT && (id>>8)<4 && ((id>>8)*32<families[idx].count); }
int ff_ms_level_index(unsigned index) { return index-FIRST_LEVEL<LEVEL_COUNT; }
static const Family *family(const uint32_t *row) { return &families[(row[1]&255)-FIRST_FAMILY]; }
static unsigned type(void) { return 12; }
static unsigned offset(const uint32_t *row) { return family(row)->first+32*(row[1]>>8); }
static const char *name_lv(const uint32_t *row,unsigned lv) {
    const Family *f=family(row);
    unsigned rank=32*(row[1]>>8)+lv;
    return names[f->first_name+(f->count!=100 && rank<f->count ? rank : 0)];
}
static const char *name(const uint32_t *row) { return name_lv(row,0); }
typedef struct {uint8_t weights[5]; const char *description[5];} ElementRule;
static const ElementRule rules[]={
#include "frontier_attributes.inc"
};
static const char *effect_text(unsigned element,unsigned ailment){
    return element<19 && ailment<5 ? rules[element].description[ailment] : 0;
}
static const char *description(void) { return "A Magnet Spike from the Frontier."; }

/* Distinguish the full Frontier rank from GU's five-bit equipment level. */
static char plain_ranks[100][sizeof("Frontier Evolution level 100 of 100.")];
static char poison_ranks[100][sizeof("Frontier Evolution level 100 of 100.\r\nDragon + Poison")];
static const char *description_lv(const uint32_t *row,unsigned lv){
    const Family *f=family(row);
    unsigned index=f->first-FIRST_LEVEL+32*(row[1]>>8)+lv;
    if(index>=LEVEL_COUNT || 32*(row[1]>>8)+lv>=f->count) return description();
    if(f->count!=100){
        const char *text=effect_text(f->attribute,f->ailment);
        return text ? text : description();
    }
    unsigned rank=(row[1]>>8)*32+lv+1;
    if(rank>100) return description();
    char *out=f->ailment==1 ? poison_ranks[rank-1] : plain_ranks[rank-1];
    if(!out[0]){
        const char head[]="Frontier Evolution level ";
        const char tail[]=" of 100.";
        unsigned n=0;
        for(unsigned j=0;j<sizeof(head)-1;j++) out[n++]=head[j];
        if(rank==100) out[n++]='1';
        if(rank>=10) out[n++]='0'+(rank/10)%10;
        out[n++]='0'+rank%10;
        for(unsigned j=0;j<sizeof(tail)-1;j++) out[n++]=tail[j];
        if(f->ailment==1){
            const char effect[]="\r\nDragon + Poison";
            for(unsigned j=0;j<sizeof(effect)-1;j++) out[n++]=effect[j];
        }
        out[n]=0;
    }
    return out;
}
static const char *description_base(const uint32_t *row){return description_lv(row,0);}
/* Borrow the standard GS record ABI, as the existing Magnet Spike port does.
 * Keep each record at a distinct address for comparison and equipment menus. */
int ff_ms_base(uint32_t *regs) {
    unsigned idx=(regs[2]&255)-FIRST_FAMILY;
    if(regs[1]!=12 || !ff_ms_family(regs[2])) return 0;
    void *manager=(void *)(uintptr_t)regs[0];
    regs[0]=0;
    if(!manager || !*(uint32_t *)((uint8_t *)manager+0x50)) return 1;
    uint32_t *donor=(uint32_t *)((Getter)(ff_main_base+0x13c208))(manager,7,1);
    if(!donor) return 1;
    const uint32_t *vt=(const uint32_t *)(uintptr_t)donor[0];
    if((uintptr_t)vt<ff_main_base+0x1400000 || (uintptr_t)vt+360>=ff_main_base+0x1800000) return 1;
    if(!vtable[2]){
        for(int j=0;j<92;j++) vtable[j]=vt[j-2];
        vtable[2+0x18/4]=(uintptr_t)type;
        vtable[2+0x3c/4]=(uintptr_t)name;
        vtable[2+0xbc/4]=(uintptr_t)name_lv;
        vtable[2+0x40/4]=(uintptr_t)description_base;
        vtable[2+0xc0/4]=(uintptr_t)description_lv;
        vtable[2+0xe4/4]=(uintptr_t)offset;
    }
    unsigned slot=idx+(regs[2]>>8);
    for (unsigned i=0;i<idx;i++) slot+=(families[i].count-1)/32;
    uint32_t *row=base_rows[slot];
    uint8_t *b=(uint8_t *)row;
    const Family *f=&families[idx];
    for(unsigned j=0;j<10;j++) row[j]=donor[j];
    row[0]=(uintptr_t)(vtable+2); row[1]=regs[2];
    *(uint16_t *)(b+8)=f->model; *(uint16_t *)(b+10)=1;
    /* GU clamps both status and attack to the saved page's native level count. */
    unsigned remaining=f->count-32*(regs[2]>>8);
    b[13]=(uint8_t)(remaining>32?32:remaining); b[14]=0; b[15]=f->rarity; b[20]=0; b[21]=f->element;
    /* Clear the donor's branches, named-weapon and special-skill fields. */
    for(unsigned j=26;j<40;j++) b[j]=0;
    regs[0]=(uintptr_t)row;
    return 1;
}

int ff_ms_level(uint32_t *regs) {
    unsigned idx=regs[2]-FIRST_LEVEL;
    if(regs[1]!=12 || idx>=LEVEL_COUNT) return 0;
    void *manager=(void *)(uintptr_t)regs[0];
    regs[0]=0;
    if(!manager || !*(uint32_t *)((uint8_t *)manager+0x88)) return 1;
    uint32_t *donor=(uint32_t *)((Getter)(ff_main_base+0x13ed08))(manager,7,1);
    if(!donor) return 1;
    Level *row=&levels[idx];
    row->vt=donor[0];
    regs[0]=(uintptr_t)row;
    return 1;
}




/* Ferias melee compound coefficients, in fire, water, thunder, dragon, ice order. */
typedef struct {uint8_t element,power,ailment,status;} HitAttribute;
static const HitAttribute tonfa_attrs[][2]={
#include "tonfa_affinities.inc"
};

static const HitAttribute dual_tonfa[]={
#include "tonfa_dual_attrs.inc"
};

const char *ff_tonfa_effect_text(unsigned id,unsigned level){
    const HitAttribute *a=0;
    if(id>=8 && id-8<sizeof(dual_tonfa)/sizeof(*dual_tonfa) && level==0) a=&dual_tonfa[id-8];
    if(id>=2 && id-2<sizeof(tonfa_attrs)/sizeof(*tonfa_attrs) && level<2) a=&tonfa_attrs[id-2][level];
    return a ? effect_text(a->element,a->ailment) : 0;
}

/* Called after GU has selected the current monster meat row for this collision.
 * The native hit continues through its own defense, stagger and HP processing. */
/* Isolated hunt diagnostics: cumulative contacts and the latest per-part observation. */
volatile uint32_t ff_attribute_trace[20];
uint32_t ff_element_hit(uintptr_t system,uintptr_t atk,uintptr_t monster,const uint8_t *meat) {
    uintptr_t actors=*(uintptr_t *)(ff_main_base+0x1885b58);
    if(!actors || !meat || !monster) return 0;
    for(unsigned i=0;i<4;i++){
        uintptr_t p=*(uintptr_t *)(actors+0x1c+4*i);
        if(!p || (atk!=p+0x3020 && atk!=p+0x30d8)) continue;
        uintptr_t info=*(uintptr_t *)(p+0x13c4);
        if(!info) return 0;
        unsigned bits=*(uint16_t *)(info+0x1c),id=*(uint16_t *)(info+0x1e);
        unsigned lv=(bits>>5)&31,element,power,status;
        if((bits&31)==12 && ff_ms_family(id)){
            const Family *f=&families[(id&255)-FIRST_FAMILY];
            unsigned rank=(id>>8)*32+lv;
            if(rank>=f->count) return 0;
            element=f->attribute;status=f->ailment;
            /* Only compound or mixed hits need a separate element value.
               GU stores the rest in the level itself and resolves them below. */
            if(!element || element>=19 || (element<=5 && !status)) return 0;
            power=powers[power_start[(id&255)-FIRST_FAMILY]+rank];
        } else if((bits&31)==25 && id>=2 && id-2<sizeof(tonfa_attrs)/sizeof(*tonfa_attrs) && lv<2){
            HitAttribute a=tonfa_attrs[id-2][lv];
            element=a.element;power=a.power;status=a.ailment;
        } else if((bits&31)==25 && id>=8 && id-8<sizeof(dual_tonfa)/sizeof(*dual_tonfa) && !lv){
            HitAttribute a=dual_tonfa[id-8];
            element=a.element;power=a.power;status=a.ailment;
        } else return 0;
        if(!element || element>=19 || (element<=5 && !status)) return 0;
        if((*(uint32_t *)(atk+0x48)&0x208000)!=0) return 0;
        const uint8_t hz[5]={3,4,5,7,6};
        unsigned sum=0,mask=0;
        for(unsigned e=0;e<5;e++){
            unsigned weight=rules[element].weights[e];
            if(!weight) continue;
            typedef unsigned (*Zone)(uintptr_t,uintptr_t,unsigned);
            unsigned zone=((Zone)(ff_main_base+0x173944))(system,monster,meat[hz[e]]);
            sum+=power*weight*zone;
            if(zone) mask|=1u<<e;
        }
        union {float f; uint32_t u;} result={.f=(float)sum/10000.0f};
        ff_attribute_trace[1]=bits; ff_attribute_trace[2]=id; ff_attribute_trace[3]=element;
        ff_attribute_trace[4]=power; ff_attribute_trace[5]=status; ff_attribute_trace[6]=mask;
        ff_attribute_trace[7]=sum; ff_attribute_trace[8]=monster; ff_attribute_trace[9]=atk;
        ff_attribute_trace[10]=*(uint32_t *)(atk+0x48);
        ff_attribute_trace[11]=*(uint16_t *)(atk+0x50);
        ff_attribute_trace[12]|=ff_attribute_trace[10]; ff_attribute_trace[13]=meat[3];
        ff_attribute_trace[14]=*(uint32_t *)(atk+0x40); ff_attribute_trace[15]=*(uint32_t *)(atk+0x4c);
        ff_attribute_trace[16]=*(uint32_t *)(atk+0x58); ff_attribute_trace[17]=*(uint32_t *)(atk+0x5c);
        ff_attribute_trace[18]=*(uint32_t *)(atk+0x60); ff_attribute_trace[19]=*(uint16_t *)(monster+0xb5f4);
        ++ff_attribute_trace[0];
        return result.u;
    }
    return 0;
}
