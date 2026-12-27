/* GPL-3.0-or-later. Layout grounded in the supplied GU 1.4.0 equipment rows. */
#include "tonfa_equipment.h"

const char ff_tonfa_starter_name[] = "Petrified Tonfa";
const char ff_tonfa_starter_description[] =
    "A basic pair of tonfa for a hunter\r\nbeginning their journey.";

static uint32_t r16(const uint8_t *p) { return p[0] | (uint32_t)p[1] << 8; }
static uint32_t r32(const uint8_t *p) { return r16(p) | r16(p+2) << 16; }
static void w16(uint8_t *p, uint32_t v) { p[0]=(uint8_t)v; p[1]=(uint8_t)(v>>8); }
static void w32(uint8_t *p, uint32_t v) { w16(p,v); w16(p+2,v>>16); }
static void copy(uint8_t *d,const uint8_t *s,uint32_t n) { while(n--) *d++=*s++; }

int ff_tonfa_equipment_init(FF_TonfaEquipment *dst, const uint8_t *base,
                          const uint8_t *levels, uint32_t bvt, uint32_t lvt)
{
    if (!dst || !base || !levels || !bvt || !lvt || (bvt|lvt)&3u) return 0;
    if (r32(base+4)!=1 || r16(base+8)!=120 || base[13]<FF_TONFA_LEVELS) return 0;
    static const uint16_t attacks[FF_TONFA_LEVELS]={60,80,90,100,110,140,170};
    static const uint8_t kire_type[FF_TONFA_LEVELS]={10,6,7,13,17,13,16}, kire_level[FF_TONFA_LEVELS]={0,0,2,2,4,6,8};
    /* Validate the actual donor identity and sharpness before touching dst. */
    for (uint32_t k=0;k<FF_TONFA_LEVELS;k++) {
        const uint8_t *p=levels+24*k;
        if (r32(p+4)!=k+1 || p[8]!=1 || p[9]!=k+1 ||
            p[10]!=kire_type[k] || p[11]!=kire_level[k]) return 0;
    }
    copy(dst->base,base,40);
    w32(dst->base,bvt);
    w16(dst->base+8,4); /* Unoccupied paired model in the native Dual Blades file table. */
    dst->base[13]=FF_TONFA_LEVELS; dst->base[14]=0; dst->base[15]=0;
    w32(dst->base+16,680);
    dst->base[20]=0; dst->base[21]=0; dst->base[22]=0;
    dst->base[26]=0; dst->base[27]=0;
    /* No inherited upgrade branches into another native weapon family. */
    for(uint32_t k=28;k<38;k++) dst->base[k]=0;
    w16(dst->base+38,1);
    for(uint32_t k=0;k<FF_TONFA_LEVELS;k++) {
        uint8_t *p=dst->levels[k];
        copy(p,levels+24*k,24); w32(p,lvt); w16(p+12,attacks[k]);
        p[14]=0; p[15]=0; w16(p+16,0); w16(p+18,0); p[20]=0;
    }
    dst->ready=1;
    return 1;
}

int ff_tonfa_identity(uint32_t type,uint32_t id,uint32_t level)
{ return type==FF_TONFA_TYPE && id==FF_TONFA_STARTER && level>=1 && level<=FF_TONFA_LEVELS; }

int ff_tonfa_base_get(FF_TonfaEquipment *s,uint32_t type,uint32_t id,const uint8_t **out)
{
    if(type!=FF_TONFA_TYPE) return 0;
    if(out) *out=s && s->ready && id==1 ? s->base : 0;
    return 1;
}
int ff_tonfa_level_get(FF_TonfaEquipment *s,uint32_t type,uint32_t index,const uint8_t **out)
{
    if(type!=FF_TONFA_TYPE) return 0;
    if(out) *out=s && s->ready && index>=1 && index<=FF_TONFA_LEVELS ? s->levels[index-1] : 0;
    return 1;
}
