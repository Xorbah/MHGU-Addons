/* GPL-3.0-or-later. MHGU 1.4.0 native lookup adapter.
 * This is ARM32 game code. Entry points receive the existing MS hook's saved
 * r0-r5/r12/lr array. Other types retain the exact previous provider chain.
 * Native category UI, acquisition, actor routing and saving are separate.
 */
#include <stdint.h>
#include "tonfa_equipment.h"
#include "greatbow.h"

extern uintptr_t ff_main_base;
extern int ff_previous_base(uint32_t *regs);
extern int ff_previous_level(uint32_t *regs);
extern int ff_previous_text(uint32_t *regs);
extern int ff_previous_create(uint32_t *regs);
extern int ff_previous_process(uint32_t *regs);
extern int ff_previous_count(uint32_t *regs);
typedef uint8_t *(*Getter)(void *,uint32_t,uint32_t);

extern int ff_ms_family(unsigned);
extern int ff_ms_level_index(unsigned);
extern int ff_ms_base(uint32_t *);
extern int ff_ms_level(uint32_t *);

/* Type 12 borrows the GS shop provider. Existing recipes keep their exact
 * rows. An extended GS table must never grant a locked Frontier family. */
static int ms_recipe(uint32_t *regs,int process) {
    if(process && ff_ms_level_index(regs[2]+1)) { regs[0]=0; return 1; }
    int handled=process ? ff_previous_process(regs) : ff_previous_create(regs);
    if(!handled){
        if(regs[1]==12) return 0;
        Getter get=(Getter)(ff_main_base+(process ? 0x70153c : 0x6f9658));
        regs[0]=(uintptr_t)get((void *)(uintptr_t)regs[0],regs[1],regs[2]);
    }
    if(regs[0] && ff_ms_family(*(uint16_t *)(uintptr_t)(regs[0]+(process ? 4 : 6)))) regs[0]=0;
    return 1;
}

static FF_TonfaEquipment equipment;
static uint32_t base_vtable[92];
static unsigned busy;

typedef struct {
    const char *name;
    uint8_t model, rarity, element;
    uint32_t price;
    uint8_t level[9];
    uint16_t item[4];
    uint8_t quantity[4];
    uint16_t first;
    const char *upgrade;
    uint8_t second[9];
    uint16_t upgrade_items[4];
    uint8_t upgrade_quantities[4];
} CatalogWeapon;
static const CatalogWeapon weapons[] = {
#include "tonfa_forge_rows.inc"
};
#define CATALOG_SIZE (sizeof(weapons)/sizeof(weapons[0]))
typedef struct {
    const char *name;
    uint16_t model,raw;
    int8_t affinity;
    uint8_t slots,rarity,kind,power,sharpness,length;
} LockedTonfa;
static const LockedTonfa locked_tonfa[]={
#include "tonfa_dual_equipment.inc"
};
enum { LOCKED_ID=8, LOCKED_LEVEL=1024, LOCKED_COUNT=sizeof(locked_tonfa)/sizeof(*locked_tonfa) };
static uint32_t locked_bases[LOCKED_COUNT][10],locked_levels[LOCKED_COUNT][6];
/* GU create and process layouts, including their native vtable pointers. */
typedef struct {
    uint32_t vt;
    uint16_t lv, id, display, items[4];
    uint8_t quantities[4], keys[4];
    uint16_t category, rank, scraps[3], scrap_counts[3], pad;
} CreateRow;
typedef struct {
    uint32_t vt;
    uint16_t id, lv, items[4];
    uint8_t quantities[4];
    uint16_t category, rank, scraps[3], scrap_counts[3];
} ProcessRow;
_Static_assert(sizeof(CreateRow)==44 && sizeof(ProcessRow)==36,"Unexpected smithy ABI");
static CreateRow creates[CATALOG_SIZE];
static ProcessRow processes[2*CATALOG_SIZE];
static uint32_t catalog_base[CATALOG_SIZE][10], catalog_level[2*CATALOG_SIZE][6];

/* The checked blacksmith.arc has Petrified Daggers at create row zero,
 * and its first seven process rows are levels 1..7. Only the recipe lookup
 * borrows type 18. The smithy keeps the selected equipment type in its object. */
static int donor_recipe(uint32_t *regs, unsigned count)
{
    if (regs[2] < count) { regs[1] = 18; return 0; }
    regs[0] = 0;
    return 1;
}

/* Both tables have the starter at row zero. The shop stores the selected
 * Greatbow type, while GU supplies its own starter Bow materials and cost. */
static CreateRow bow_creates[GB_FORGES-1];
/* Keep the stable Greatbow recipe rows with the shop's message resource.
 * Their lifetime matches the smithy. This leaves a page in the fixed
 * resident module for the Greatbow Art callbacks. */
static ProcessRow *bow_processes;
void ff_gb_init_processes(void *storage) {
    bow_processes=storage;
    volatile uint8_t *p=storage;
    for (unsigned i=0;i<(GB_LEVELS-1)*sizeof(ProcessRow);i++) p[i]=0;
}
typedef struct { uint16_t item[3]; uint8_t qty[3]; } BowCost;
static const BowCost bow_upgrades[] = {
    {{320,319,318},{3,4,6}}, /* Petrified Greatbow */
    {{1430,1425,1431},{1,3,5}}, /* Hornstake */
    {{714,711,458},{3,2,2}}, /* Nightwatch */
    {{1128,1121,1133},{2,4,1}}, /* Nightspike */
    {{1151,1145,467},{2,4,2}}, /* Frosttusk */
    {{1358,1356,1362},{1,4,2}}, /* Cinderedge Lv 2 introduces the G Rank Tailedge */
    {{1254,1246,1243},{3,2,4}}, /* Stormhowl */
    {{1430,1434,1425},{3,2,6}}, /* Dreadhorn */
    {{1331,1325,1336},{3,4,3}}, /* Silktide */
    {{1460,1447,1457},{2,3,1}}, /* Eclipse */
    {{1703,1699,1705},{1,4,4}}, /* Comet Lance */
    {{1656,1654,1655},{2,5,3}}, /* Black Ruin */
    {{1210,1207,1215},{3,4,1}}, /* Kingspyre */
    {{1408,1413,1405},{3,2,5}}, /* Gilt Razor */
    {{1652,1651,1649},{1,4,6}}, /* Siegefall */
    {{689,686,461},{2,4,2}}, /* Emberbill */
    {{736,738,740},{1,3,2}}, /* Thornshriek */
    {{600,597,592},{4,3,5}}, /* Blue Streak */
    {{613,610,455},{4,3,2}}, /* Fanglock */
    {{1535,1531,1533},{2,3,2}}, /* Skyneedle */
    {{879,882,876},{3,2,5}}, /* Abyssal Coil */
    {{329,325,332},{3,4,2}}, /* Petrified Greatbow Lv 3 */
    {{1427,1430,1433},{3,4,2}}, /* Hornstake Lv 3 */
    {{712,715,459},{3,4,2}}, /* Nightwatch Lv 3 */
    {{1129,1126,1122},{3,4,2}}, /* Nightspike Lv 3 */
    {{1147,1149,1151},{3,4,2}}, /* Frosttusk Lv 3 */
    {{1356,1353,1359},{3,4,2}}, /* Cinderedge Lv 3 */
    {{1249,1254,1246},{3,4,2}}, /* Stormhowl Lv 3 */
    {{1435,1427,1430},{3,4,2}}, /* Dreadhorn Lv 3 */
    {{1328,1325,1331},{3,4,2}}, /* Silktide Lv 3 */
    {{1447,1460,1453},{3,4,2}}, /* Eclipse Lv 3 */
    {{1699,1701,1697},{3,4,2}}, /* Comet Lance Lv 3 */
    {{1657,1655,1656},{3,4,1}}, /* Black Ruin Lv 3 */
    {{1210,1207,1212},{3,4,2}}, /* Kingspyre Lv 3 */
    {{1408,1411,1416},{3,4,2}}, /* Gilt Razor Lv 3 */
    {{1651,1649,1650},{3,4,1}}, /* Siegefall Lv 3 */
    {{687,694,462},{3,4,2}}, /* Emberbill Lv 3 */
    {{738,732,740},{3,4,2}}, /* Thornshriek Lv 3 */
    {{598,593,601},{3,4,2}}, /* Blue Streak Lv 3 */
    {{611,606,614},{3,4,2}}, /* Fanglock Lv 3 */
    {{1529,1531,1535},{3,4,2}}, /* Skyneedle Lv 3 */
    {{879,882,884},{3,4,2}}, /* Abyssal Coil Lv 3 */
    {{1181,1176,1173},{3,4,6}}, /* Queenspine Lv 2 */
    {{1182,1179,1184},{2,4,1}}, /* Queenspine Lv 3 */
    {{1085,1074,1081},{2,4,4}}, /* Slagknuckle Lv 2 */
    {{1086,1075,1090},{2,4,1}}, /* Slagknuckle Lv 3 */
    {{999,996,993},{3,4,5}}, /* Shearwake Lv 2 */
    {{1000,997,994},{3,5,6}}, /* Shearwake Lv 3 */
    {{981,978,969},{3,5,3}}, /* Breakwater Lv 2 */
    {{982,979,970},{2,5,2}}, /* Breakwater Lv 3 */
    {{1783,458,528},{3,2,4}}, /* Catnap Lv 2 */
    {{1784,459,529},{2,3,3}}, /* Catnap Lv 3 */
    {{1783,455,313},{3,2,3}}, /* Cutpurse Lv 2 */
    {{1784,85,456},{2,2,3}}, /* Cutpurse Lv 3 */
    {{546,1019,541},{3,2,4}}, /* Vespersting Lv 2 */
    {{547,1020,543},{3,2,5}}, /* Vespersting Lv 3 */
};
_Static_assert(sizeof bow_upgrades / sizeof *bow_upgrades == 2*GB_MULTI, "Missing upgrade cost");
static const BowCost bow_materials[] = {
    {{1429,1431,1424},{1,4,3}}, /* Majestic Horn, Diablos Fang, Diablos Carapace */
    {{713,718,457},{2,2,2}},    /* Malfestio Wingtalon, Tailfeather, Sleep Sac */
    {{1127,1125,1120},{2,3,3}}, /* Nargacuga Cutwing, Tailspike, Blackfur */
    {{1150,1144,466},{2,4,2}},  /* Amber Fang+, Barioth Carapace, Freezer Sac */
    {{1359,1355,1349},{1,3,4}}, /* Glavenus Tailpiece, Pyroshell+, Carapace */
    {{1253,1245,1242},{2,2,4}}, /* Zinogre Shocker+, Horn+, Electrofur */
    {{1430,1427,1433},{2,4,2}}, /* Diablos Hardhorn, Chine, Tailcase+ */
    {{1330,1324,1335},{3,4,3}}, /* Mizutsune Fin+, Purplefur+, Bubblefoam+ */
    {{1459,1446,1456},{2,4,1}}, /* Gore Magala Feeler+, Wing+, Nyctgem */
    {{1699,1701,1697},{3,4,1}}, /* Valstrax Lancewing+, Spineshell+, Helixtail */
    {{1656,1655,1657},{1,3,4}}, /* Fatalis Evil Eye, Hardhorn, Fellwing */
    {{1209,1206,1214},{2,4,1}}, /* Rathalos Wing, Carapace, Ruby */
    {{1407,1404,1417},{2,5,2}}, /* Seregios Airblade, Slavescale, Wingtalon */
    {{1650,1649,1651},{2,5,3}}, /* Lao-Shan Hardhorn, Cortex, Megaclaw */
    {{691,688,460},{1,2,2}},    /* Giant Beak, Kut-Ku Ear, Flame Sac */
    {{735,737,739},{1,3,2}},    /* Sharpened Beak, Garuga Wing, Tail */
    {{599,596,591},{3,2,4}},    /* Velocidrome Claw, Hide, Velociprey Scale */
    {{612,609,454},{3,3,2}},    /* Gendrome Fang, Hide, Paralysis Sac */
    {{1534,1530,1528},{2,4,3}}, /* Kirin Azure Horn, Mane, Hide+ */
    {{878,881,875},{3,2,5}},    /* Shell Shocker+, Lagiacrus Horn+, Scale+ */
    {{550,553,559},{3,3,4}},    /* Vespoid Wing, Hornetaur Shell, Konchu Shell */
    {{552,557,561},{3,3,4}},    /* Both Razorwings, Konchu Cortex */
    {{561,539,562},{6,4,2}},    /* Cortex, Monster Essence, Shocking Extract */
    {{563,552,539},{5,3,2}},     /* Shocking Jelly, Vespoid Razorwing, Essence */
    {{333,428,331},{1,2,3}}, /* Adamant Spine */
    {{441,1435,1430},{1,2,3}}, /* Faultbreaker */
    {{439,723,719},{1,2,3}}, /* Dreamwarden */
    {{1135,1137,1129},{1,2,3}}, /* Moonless Fang */
    {{441,1155,1151},{1,2,3}}, /* Glacial Tusk */
    {{1365,1367,1362},{1,2,3}}, /* Caldera Edge */
    {{1257,1254,1251},{1,2,3}}, /* Tempest Howl */
    {{441,1434,1430},{1,2,3}}, /* Worldsplitter */
    {{1339,1331,1336},{1,2,3}}, /* Pearlcurrent */
    {{1457,1460,1447},{1,2,3}}, /* Umbral Eclipse */
    {{1703,1699,1705},{1,2,3}}, /* Starfall Lance */
    {{1662,1656,1657},{1,1,3}}, /* Last Cataclysm */
    {{1215,1210,1214},{1,1,1}}, /* Crownfire */
    {{1421,1408,1413},{1,2,3}}, /* Gilded Tempest */
    {{1652,1650,1649},{1,2,3}}, /* Citadel's End */
    {{690,696,692},{1,2,3}}, /* Sunburst Beak */
    {{439,742,736},{1,2,3}}, /* Venom Anthem */
    {{439,602,601},{1,1,3}}, /* Cobalt Rush */
    {{439,615,456},{1,1,3}}, /* Nervebinder */
    {{1553,1535,1533},{1,2,3}}, /* Heavenpiercer */
    {{890,892,879},{1,2,3}}, /* Maelstrom Coil */
    {{1180,1175,1178},{2,4,3}}, /* Queenspine */
    {{1084,1073,1080},{2,3,4}}, /* Slagknuckle */
    {{998,995,992},{2,4,4}}, /* Shearwake */
    {{980,977,969},{2,4,1}}, /* Breakwater */
    {{1783,312,276},{1,2,6}}, /* Catnap */
    {{1783,278,294},{2,5,4}}, /* Cutpurse */
    {{544,1015,542},{3,3,4}}, /* Vespersting */
    {{1709,1707,1712},{2,4,3}}, /* Gilded Sting */
    {{1026,1022,1030},{3,5,1}}, /* Queen's Aegis */
};
_Static_assert(sizeof bow_materials / sizeof bow_materials[0] == GB_LAST-1, "Missing Greatbow recipe");
static int greatbow_recipe(uint32_t *regs,int process)
{
    unsigned index=regs[2];
    if (!index) { regs[1]=17; return 0; }
    regs[0]=0;
    if (process && bow_processes && index<GB_LEVELS) {
        unsigned id=gb_owner(index+1);
        unsigned lv=index+2-gb_first(id);
        ProcessRow *r=&bow_processes[index-1];
        r->vt=ff_main_base+0x17682e4; r->id=id; r->lv=lv;
        if (lv>1 || gb_upgrade_only(id)) {
            const BowCost *cost=lv>1 ? &bow_upgrades[gb_upgrade_index(id,lv)] : &bow_materials[id-2];
            for (unsigned j=0;j<3;j++) {
                r->items[j]=cost->item[j];
                r->quantities[j]=cost->qty[j];
            }
        }
        regs[0]=(uintptr_t)r;
    } else if (!process && index<GB_FORGES) {
            /* Dense forge list skips all upgrade-only equipment IDs. */
            unsigned id=index<GB_CHITINWEAVE ? index+1 : GB_RATHIAN+index-GB_CHITINWEAVE;
            CreateRow *r=&bow_creates[index-1];
            r->vt=ff_main_base+0x1768234; r->id=id; r->lv=1;
            /* The insect starter is visible even before the first carve. */
            r->keys[0]=(id==GB_CHITINWEAVE) ? 0 : 2;
            for (unsigned j=0;j<3;j++) {
                r->items[j]=bow_materials[id-2].item[j];
                r->quantities[j]=bow_materials[id-2].qty[j];
            }
            regs[0]=(uintptr_t)r;
    }
    return 1;
}

int ff_forge_create(uint32_t *regs)
{
    if (regs[1]==26) return greatbow_recipe(regs,0);
    if (regs[1]==12) return ms_recipe(regs,0);
    if (regs[1] != FF_TONFA_TYPE) return ff_previous_create(regs);
    unsigned row = regs[2];
    if (row == 0 || row > CATALOG_SIZE) return donor_recipe(regs, 1);
    const CatalogWeapon *w = &weapons[row-1];
    CreateRow *recipe = &creates[row-1];
    recipe->vt = ff_main_base+0x1768234;
    recipe->lv = 1;
    recipe->id = row+1;
    for (unsigned j=0;j<4;j++) {
        recipe->items[j]=w->item[j];
        recipe->quantities[j]=w->quantity[j];
    }
    regs[0]=(uintptr_t)recipe;
    return 1;
}

int ff_forge_process(uint32_t *regs)
{
    if (regs[1]==26) return greatbow_recipe(regs,1);
    if (regs[1]==12) return ms_recipe(regs,1);
    if (regs[1] != FF_TONFA_TYPE) return ff_previous_process(regs);
    if(regs[2]<FF_TONFA_LEVELS) return donor_recipe(regs,FF_TONFA_LEVELS);
    for(unsigned k=0;k<CATALOG_SIZE;k++) {
        const CatalogWeapon *w=&weapons[k];
        unsigned level=regs[2]+2-w->first;
        if(level!=1 && !(level==2 && w->upgrade)) continue;
        ProcessRow *row=&processes[2*k+level-1];
        row->vt=ff_main_base+0x17682e4;
        row->id=k+2; row->lv=level;
        if(level==2) for(unsigned j=0;j<4;j++) {
            row->items[j]=w->upgrade_items[j];
            row->quantities[j]=w->upgrade_quantities[j];
        }
        regs[0]=(uintptr_t)row; return 1;
    }
    regs[0]=0; return 1;
}

int ff_forge_count(uint32_t *regs)
{
    return (regs[1] == FF_TONFA_TYPE || regs[1] == 26) ? 1 : ff_previous_count(regs);
}

int ff_forge_text(uint32_t *regs)
{
    /* Chain DE and MS first. Use the resource allocator as in the upstream
     * GPL-3.0-or-later ms_class.c forge label implementation. */
    int result = ff_previous_text(regs);
    uint8_t *msg = (uint8_t *)(uintptr_t)regs[4];
    if (!msg || *(uint32_t *)(msg + 0x88) != 207) return result;
    const char *resource = *(const char **)(msg + 0x8c);
    const char *key = "LbShop_EqMakeMsg";
    if (!resource) return result;
    while (*key && *resource == *key) { ++resource; ++key; }
    if (*key || (*resource && *resource != '_')) return result;
    const char **old = *(const char ***)(msg + 0x98);
    if (!old) return result;
    typedef void *(*Alloc)(void *, unsigned);
    Alloc alloc = (*(Alloc **)msg)[0x40/4];
    const char **labels = alloc(msg, 209 * sizeof(*labels)+(GB_LEVELS-1)*sizeof(ProcessRow));
    if (!labels) return result;
    ff_gb_init_processes(labels+209);
    for (unsigned i = 0; i < 207; ++i) labels[i] = old[i];
    labels[207] = "Tonfa";
    labels[208] = "Greatbow";
    *(const char ***)(msg + 0x98) = labels;
    *(uint32_t *)(msg + 0x88) = 209;
    return result;
}

static uint32_t type(void) { return FF_TONFA_TYPE; }
static uint32_t offset(const uint32_t *row) { if(row[1]>=LOCKED_ID) return LOCKED_LEVEL+row[1]-LOCKED_ID; return row[1]==1 ? 1 : weapons[row[1]-2].first; }
static const char *name(const uint32_t *row) {
    if(row[1]>=LOCKED_ID) return locked_tonfa[row[1]-LOCKED_ID].name;
    return row[1]==1 ? ff_tonfa_starter_name : weapons[row[1]-2].name;
}
static const char *name_at_level(const uint32_t *row,unsigned level) {
    if(row[1]!=1 && row[1]<LOCKED_ID && level && weapons[row[1]-2].upgrade) return weapons[row[1]-2].upgrade;
    return name(row);
}
extern const char *ff_tonfa_effect_text(unsigned,unsigned);
static const char *description_lv(const uint32_t *row,unsigned lv){
    const char *text=ff_tonfa_effect_text(row[1],lv);
    if(text) return text;
    return row[1]==1 ? ff_tonfa_starter_description : "A pair of tonfa from the Frontier.";
}
static const char *description(const uint32_t *row) {
    const char *text=ff_tonfa_effect_text(row[1],0);
    if(text) return text;
    return row[1]==1 ? ff_tonfa_starter_description : "A pair of tonfa from the Frontier.";
}

static int initialize(void *manager)
{
    if(!manager||busy) return 0;
    busy=1;
    /* Native getters dereference these resource fields without null checks.
     * Loading/unloading is not evidence that the resident tables are ready. */
    if(!*(const uint32_t *)((const uint8_t *)manager+0x78) ||
       !*(const uint32_t *)((const uint8_t *)manager+0xb0)) goto fail;
    Getter base=(Getter)(ff_main_base+0x13c208u);
    Getter level=(Getter)(ff_main_base+0x13ed08u);
    const uint8_t *donor=base(manager,18,1);
    const uint8_t *levels[FF_TONFA_LEVELS];
    uint8_t copy[24*FF_TONFA_LEVELS];
    if(!donor) goto fail;
    uint32_t vt=*(const uint32_t *)donor;
    /* DB virtuals and RTTI come from verified main, never another mod's table.
     * Refuse foreign vtables instead of blindly copying executable pointers.
     */
    if(vt<ff_main_base+0x1400000u || vt+360>ff_main_base+0x1800000u || vt&3u) goto fail;
    const uint32_t *original=(const uint32_t *)(uintptr_t)vt;
    if(original[0x18/4]<ff_main_base || original[0x18/4]>=ff_main_base+0x1400000u) goto fail;
    if(((uint32_t (*)(const void *))(uintptr_t)original[0x18/4])(donor)!=18) goto fail;
    for(unsigned i=0;i<FF_TONFA_LEVELS;i++) {
        levels[i]=level(manager,18,i+1);
        if(!levels[i]) goto fail;
        for(unsigned j=0;j<24;j++) copy[24*i+j]=levels[i][j];
    }
    /* Validate rows before exposing any private virtual table to callers. */
    if(!ff_tonfa_equipment_init(&equipment,donor,copy,
            (uint32_t)(uintptr_t)(base_vtable+2),*(const uint32_t *)levels[0])) goto fail;
    for(unsigned i=0;i<92;i++) base_vtable[i]=original[(int)i-2];
    base_vtable[2+0x18/4]=(uint32_t)(uintptr_t)type;
    base_vtable[2+0x3c/4]=(uint32_t)(uintptr_t)name;
    base_vtable[2+0x40/4]=(uint32_t)(uintptr_t)description;
    base_vtable[2+0xbc/4]=(uint32_t)(uintptr_t)name_at_level;
    base_vtable[2+0xc0/4]=(uint32_t)(uintptr_t)description_lv;
    base_vtable[2+0xe4/4]=(uint32_t)(uintptr_t)offset;
    /* Own sound family; resource routing must bind it before equip is enabled. */
    equipment.base[10]=1;equipment.base[11]=0;
    busy=0;return 1;
fail:
    equipment.ready=0;busy=0;return 0;
}

extern int ff_greatbow_row(uint32_t *, int);

int ff_native_base(uint32_t *regs)
{
    if(ff_greatbow_row(regs,0)) return 1;
    if(ff_ms_base(regs)) return 1;
    if(regs[1]!=FF_TONFA_TYPE) return ff_previous_base(regs);
    const uint8_t *row=0;
    unsigned id=regs[2];
    if(id-LOCKED_ID<LOCKED_COUNT && initialize((void *)(uintptr_t)regs[0])){
        const LockedTonfa *w=&locked_tonfa[id-LOCKED_ID];
        uint32_t *record=locked_bases[id-LOCKED_ID];
        uint8_t *b=(uint8_t *)record;
        for(unsigned j=0;j<40;j++) b[j]=equipment.base[j];
        record[1]=id; *(uint16_t *)(b+8)=w->model;
        b[13]=1; b[15]=w->rarity; b[21]=w->kind; b[22]=0;
        *(uint16_t *)(b+38)=LOCKED_LEVEL+id-LOCKED_ID;
        regs[0]=(uintptr_t)b; return 1;
    }
    if(id>=1 && id<=1+CATALOG_SIZE && initialize((void *)(uintptr_t)regs[0])) {
        row=equipment.base;
        if(id!=1) {
            const CatalogWeapon *w=&weapons[id-2];
            uint8_t *b=(uint8_t *)catalog_base[id-2];
            for(unsigned j=0;j<40;j++) b[j]=row[j];
            catalog_base[id-2][1]=id;
            *(uint16_t *)(b+8)=w->model;
            b[13]=w->upgrade ? 2 : 1; b[15]=w->rarity; b[21]=w->element;
            catalog_base[id-2][4]=w->price;
            *(uint16_t *)(b+38)=w->first;
            row=b;
        }
    }
    regs[0]=(uint32_t)(uintptr_t)row;
    return 1;
}

int ff_native_level(uint32_t *regs)
{
    if(ff_greatbow_row(regs,1)) return 1;
    if(ff_ms_level(regs)) return 1;
    if(regs[1]!=FF_TONFA_TYPE) return ff_previous_level(regs);
    const uint8_t *row=0;
    unsigned index=regs[2];
    if(index-LOCKED_LEVEL<LOCKED_COUNT && initialize((void *)(uintptr_t)regs[0])){
        unsigned n=index-LOCKED_LEVEL;
        const LockedTonfa *w=&locked_tonfa[n];
        uint32_t *record=locked_levels[n];
        uint8_t *l=(uint8_t *)record;
        for(unsigned j=0;j<24;j++) l[j]=equipment.levels[0][j];
        record[1]=index; l[8]=LOCKED_ID+n; l[9]=1; l[10]=w->sharpness; l[11]=w->length;
        *(uint16_t *)(l+12)=w->raw; l[14]=0; l[15]=(uint8_t)w->affinity;
        *(uint16_t *)(l+16)=w->power; *(uint16_t *)(l+18)=0; l[20]=w->slots;
        regs[0]=(uintptr_t)l; return 1;
    }
    if(index>=1 && index<=FF_TONFA_LEVELS+2*CATALOG_SIZE && initialize((void *)(uintptr_t)regs[0])) {
        if(index<=FF_TONFA_LEVELS) ff_tonfa_level_get(&equipment,FF_TONFA_TYPE,index,&row);
        else for(unsigned k=0;k<CATALOG_SIZE;k++) {
            const CatalogWeapon *w=&weapons[k];
            unsigned lv=index-w->first+1;
            if(lv!=1 && !(lv==2 && w->upgrade)) continue;
            const uint8_t *stats=lv==1 ? w->level : w->second;
            uint8_t *l=(uint8_t *)catalog_level[index-FF_TONFA_LEVELS-1];
            for(unsigned j=0;j<24;j++) l[j]=equipment.levels[0][j];
            catalog_level[index-FF_TONFA_LEVELS-1][1]=index;
            l[8]=k+2; l[9]=lv;
            for(unsigned j=0;j<8;j++) l[10+j]=stats[j];
            l[20]=stats[8];
            row=l; break;
        }
    }
    regs[0]=(uint32_t)(uintptr_t)row;
    return 1;
}

/* Inventory/preview convenience getter takes an equipment record rather than
 * a raw type/id pair. Native data starts at +4 in that wrapper record.
 */
int ff_native_entry_c(uint32_t *regs)
{
    const uint16_t *entry=(const uint16_t *)(uintptr_t)regs[1];
    if(!entry) return 0;
    unsigned type=entry[2]&31u;
    if(type==12 && ff_ms_family(entry[3])){
        uint32_t request[3]={regs[0],type,entry[3]};
        ff_ms_base(request);regs[0]=request[0];return 1;
    }
    if(type!=FF_TONFA_TYPE && type!=26) return 0;
    uint32_t request[8]={regs[0],type,entry[3],0,0,0,0,0};
    ff_native_base(request);regs[0]=request[0];return 1;
}

/* The stock file table has 199 left/right pairs. Private models beyond it
 * use the same queued archive loader and resolve by their mounted MOD hash. */
static const uint32_t virtual_models[][2]={
#include "tonfa_virtual_models.inc"
};
enum {PRIVATE_MODEL=200,PRIVATE_FILE=0x54000,MODEL_COUNT=sizeof(virtual_models)/sizeof(*virtual_models)};
unsigned ff_model_file(unsigned slot,unsigned side){
    if(slot-PRIVATE_MODEL>=MODEL_COUNT || side>1) return 0;
    return PRIVATE_FILE+2*(slot-PRIVATE_MODEL)+side;
}
extern int ff_previous_file(uint32_t *);
int ff_tonfa_file_id(uint32_t *regs){
    unsigned index=regs[1]-PRIVATE_FILE;
    if(index>=2*MODEL_COUNT) return ff_previous_file(regs);
    typedef void *(*Find)(void *,uintptr_t,unsigned,unsigned);
    void *manager=*(void **)(ff_main_base+0x2126a64);
    regs[0]=0;
    if(manager){
        Find find=(*(Find **)manager)[0x38/4];
        regs[0]=(uintptr_t)find(manager,(uintptr_t)find,virtual_models[index/2][index%2],0x58a15856);
    }
    return 1;
}
