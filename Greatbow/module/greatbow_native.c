// SPDX-License-Identifier: GPL-3.0-or-later
// Greatbow starter equipment provider for the pinned English GU executable.
#include "greatbow.h"
extern uintptr_t ff_main_base;
enum { GB_EQUIPMENT_TYPE = 26, BOW_EQUIPMENT_TYPE = 17 };
static uint32_t base_rows[GB_LAST][10], level_rows[GB_LEVELS][9], virtuals[92];
static const struct {
    const char *name, *description;
    uint16_t raw, price;
    uint8_t model;
    int8_t affinity;
    uint8_t rarity, element, power;
} bows[] = {
    {"Petrified Greatbow","Plant the bow and draw fully to fire a greatarrow.",50,0,2,80,0,0,0},
    {"Hornstake","A Diablos horn braces a heavy bow built for crushing single hits.",108,15000,11,0,5,0,0},
    {"Nightwatch","Malfestio plumes adorn a greatbow that strengthens Sleep Coating.",62,4200,24,55,2,0,0},
    {"Nightspike","Nargacuga cutwings give Adept hunters a longer precision release.",64,5400,25,80,2,0,0},
    {"Frosttusk","Amber tusks frame a Barioth greatbow whose greatarrows carry ice.",78,12000,27,25,4,5,16},
    {"Cinderedge","A Glavenus tail blade fires searing greatarrows. Boosts Blast Coating.",91,18500,33,10,5,1,24},
    {"Stormhowl","Zinogre shockers feed thunder into the limbs. Boosts Paralysis Coating.",86,17500,36,20,5,3,26},
    {"Dreadhorn","Paired Diablos hardhorns trade affinity for crushing force.",160,38000,40,-30,8,0,0},
    {"Silktide","Mizutsune fins flex swiftly for a shorter draw. Inflicts water damage.",78,16500,43,20,5,2,22},
    {"Eclipse","Gore Magala feelers guide dragon greatarrows to a critical strike.",87,21500,44,65,6,4,20},
    {"Comet Lance","Valstrax lancewings launch piercing greatarrows at extreme speed.",108,44000,45,10,8,0,0},
    {"Black Ruin","Fatalis horns and fellwings unleash ruinous dragon greatarrows.",149,65000,46,5,9,4,42},
    {"Kingspyre","Rathalos wings frame a blazing greatarrow with high affinity.",96,20500,47,25,5,1,32},
    {"Gilt Razor","Seregios bladescales reward a precise release at full draw.",100,23500,48,40,6,0,0},
    {"Siegefall","A Lao-Shan horn stores immense force. Hold after full draw.",136,48000,49,-10,8,4,18},
    {"Emberbill","A Kut-Ku beak cradles the flame sac. Boosts Exhaust Coating.",60,2600,50,10,1,1,14},
    {"Thornshriek","Barbed Garuga wings deliver fire and stronger Poison Coating.",83,13500,51,30,4,1,18},
    {"Blue Streak","Light Velocidrome claws shorten recovery after firing.",63,1800,52,30,1,0,0},
    {"Fanglock","Gendrome fangs strengthen Paralysis Coating.",65,2800,53,10,1,0,0},
    {"Skyneedle","A Kirin thunderhorn channels lightning into swift greatarrows.",82,26500,54,45,6,3,40},
    {"Abyssal Coil","Lagiacrus shockers power piercing thunder greatarrows.",94,19500,55,10,5,3,22},
    {"Chitinweave","Vespoid wings lash a Hornetaur core to Konchu shell.",61,2100,56,15,1,0,0},
    {"Razorweave","G-rank razorwings flex under a mantle of Konchu cortex.",123,17000,57,20,7,0,0},
    {"Bastionwing","Layered cortex and cured resin stiffen the limbs for raw force.",166,29000,58,15,8,0,0},
    {"Voltwing","Great Thunderbug jelly feeds thunder into each greatarrow.",145,29000,59,20,8,3,38},
    {"Adamant Spine","Plant the bow and draw fully to fire a greatarrow.",140,18000,60,80,7,0,0},
    {"Faultbreaker","A Diablos horn braces a heavy bow built for crushing single hits.",174,35500,61,0,7,0,0},
    {"Dreamwarden","Malfestio plumes adorn a greatbow that strengthens Sleep Coating.",140,21500,62,55,7,0,0},
    {"Moonless Fang","Nargacuga cutwings give Adept hunters a longer precision release.",145,26500,63,80,7,0,0},
    {"Glacial Tusk","Amber tusks frame a Barioth greatbow whose greatarrows carry ice.",151,32000,64,25,7,5,38},
    {"Caldera Edge","A Glavenus tail blade fires searing greatarrows. Boosts Blast Coating.",170,38500,65,10,7,1,46},
    {"Tempest Howl","Zinogre shockers feed thunder into the limbs. Boosts Paralysis Coating.",161,38000,66,20,7,3,52},
    {"Worldsplitter","Paired Diablos hardhorns trade affinity for crushing force.",214,55000,67,-30,9,0,0},
    {"Pearlcurrent","Mizutsune fins flex swiftly for a shorter draw. Inflicts water damage.",141,36500,68,20,7,2,46},
    {"Umbral Eclipse","Gore Magala feelers guide dragon greatarrows to a critical strike.",151,42000,69,65,8,4,42},
    {"Starfall Lance","Valstrax lancewings launch piercing greatarrows at extreme speed.",161,58000,70,10,9,0,0},
    {"Last Cataclysm","Fatalis horns and fellwings unleash ruinous dragon greatarrows.",202,65500,71,5,9,4,62},
    {"Crownfire","Rathalos wings frame a blazing greatarrow with high affinity.",168,40000,92,25,7,1,54},
    {"Gilded Tempest","Seregios bladescales reward a precise release at full draw.",163,42000,94,40,8,0,0},
    {"Citadel's End","A Lao-Shan horn stores immense force. Hold after full draw.",183,60000,95,-10,9,4,37},
    {"Sunburst Beak","A Kut-Ku beak cradles the flame sac. Boosts Exhaust Coating.",149,24500,96,10,7,1,36},
    {"Venom Anthem","Barbed Garuga wings deliver fire and stronger Poison Coating.",152,35000,97,30,7,1,40},
    {"Cobalt Rush","Light Velocidrome claws shorten recovery after firing.",148,22000,98,30,7,0,0},
    {"Nervebinder","Gendrome fangs strengthen Paralysis Coating.",152,23500,99,10,7,0,0},
    {"Heavenpiercer","A Kirin thunderhorn channels lightning into swift greatarrows.",146,47500,87,45,8,3,62},
    {"Maelstrom Coil","Lagiacrus shockers power piercing thunder greatarrows.",157,39000,89,10,7,3,47},
    {"Queenspine","Rathian tail barbs carry fire. Poison Coating always builds up.",74,6800,100,15,3,1,15},
    {"Slagknuckle","Brach pounders amplify Blast Coating and reward a long hold.",96,11800,101,0,4,0,0},
    {"Shearwake","Paired Ceanataur claws guide piercing greatarrows. Quick recovery.",85,7100,102,35,3,0,0},
    {"Breakwater","Hermitaur shields add defense. Water shots boost Exhaust Coating.",81,5900,103,0,2,2,16},
    {"Catnap","A Felyne acorn bow with a faster draw and stronger Sleep Coating.",58,3200,164,15,2,0,0},
    {"Cutpurse","A Melynx bow with quick recovery and stronger Paralysis Coating.",61,3900,165,40,2,0,0},
    {"Vespersting","Seltas horn and Bnahabra wings launch swift Water shots. Boosts Paralysis Coating.",86,7800,166,20,4,2,14},
    {"Gilded Sting","Ahtal-Ka silk binds gold foreblades. Swift Water arrows boost Paralysis Coating.",160,58000,167,25,9,2,38},
    {"Queen's Aegis","Seltas Queen claws brace a heavy shell. Boosts Exhaust Coating.",177,42000,168,15,8,0,0},
};
_Static_assert(sizeof bows / sizeof bows[0] == GB_LAST, "Missing Greatbow row");
static const struct { uint8_t raw, power; } improved[] = {
    {66,0}, /* Petrified Greatbow */
    {131,0}, /* Hornstake */
    {80,0}, /* Nightwatch */
    {83,0}, /* Nightspike */
    {101,24}, /* Frosttusk */
    {118,32}, /* Cinderedge */
    {112,36}, /* Stormhowl */
    {179,0}, /* Dreadhorn */
    {97,31}, /* Silktide */
    {105,28}, /* Eclipse */
    {126,0}, /* Comet Lance */
    {166,48}, /* Black Ruin */
    {122,40}, /* Kingspyre */
    {121,0}, /* Gilt Razor */
    {150,24}, /* Siegefall */
    {81,21}, /* Emberbill */
    {105,26}, /* Thornshriek */
    {85,0}, /* Blue Streak */
    {87,0}, /* Fanglock */
    {101,48}, /* Skyneedle */
    {115,32}, /* Abyssal Coil */
    {84,0}, /* Petrified Greatbow Lv 3 */
    {150,0}, /* Hornstake Lv 3 */
    {115,0}, /* Nightwatch Lv 3 */
    {106,0}, /* Nightspike Lv 3 */
    {126,30}, /* Frosttusk Lv 3 */
    {147,38}, /* Cinderedge Lv 3 */
    {139,43}, /* Stormhowl Lv 3 */
    {196,0}, /* Dreadhorn Lv 3 */
    {121,38}, /* Silktide Lv 3 */
    {130,34}, /* Eclipse Lv 3 */
    {143,0}, /* Comet Lance Lv 3 */
    {184,54}, /* Black Ruin Lv 3 */
    {145,46}, /* Kingspyre Lv 3 */
    {142,0}, /* Gilt Razor Lv 3 */
    {166,30}, /* Siegefall Lv 3 */
    {117,28}, /* Emberbill Lv 3 */
    {130,32}, /* Thornshriek Lv 3 */
    {119,0}, /* Blue Streak Lv 3 */
    {121,0}, /* Fanglock Lv 3 */
    {121,54}, /* Skyneedle Lv 3 */
    {137,39}, /* Abyssal Coil Lv 3 */
    {97,24}, /* Queenspine Lv 2 */
    {155,34}, /* Queenspine Lv 3 */
    {118,0}, /* Slagknuckle Lv 2 */
    {170,0}, /* Slagknuckle Lv 3 */
    {108,0}, /* Shearwake Lv 2 */
    {148,0}, /* Shearwake Lv 3 */
    {105,26}, /* Breakwater Lv 2 */
    {162,37}, /* Breakwater Lv 3 */
    {79,0}, /* Catnap Lv 2 */
    {141,0}, /* Catnap Lv 3 */
    {84,0}, /* Cutpurse Lv 2 */
    {147,0}, /* Cutpurse Lv 3 */
    {106,21}, /* Vespersting Lv 2 */
    {135,30}, /* Vespersting Lv 3 */
};
_Static_assert(sizeof improved / sizeof *improved == 2*GB_MULTI, "Missing direct upgrade");
typedef const unsigned char *(*RowGetter)(void *, unsigned, unsigned);
static unsigned equipment_type(void) { return GB_EQUIPMENT_TYPE; }
static const char *weapon_name(const uint32_t *base) { return bows[base[1]-1].name; }
static const char *description(const uint32_t *base) { return bows[base[1]-1].description; }

int ff_greatbow_row(uint32_t *regs, int level) {
    if (regs[1] != GB_EQUIPMENT_TYPE) return 0;
    unsigned char *mgr = (void *)(uintptr_t)regs[0];
    regs[0] = 0;
    unsigned index=regs[2];
    if (index-1 >= (level ? GB_LEVELS : GB_LAST) || !mgr || !*(uint32_t *)(mgr + (level ? 0xac : 0x74))) return 1;
    unsigned id=level ? gb_owner(index) : index;
    RowGetter get = (RowGetter)(ff_main_base + (level ? 0x13ed08 : 0x13c208));
    const unsigned char *donor = get(mgr, BOW_EQUIPMENT_TYPE, 1);
    if (!donor || *(const uint32_t *)(donor+4) != 1) return 1;
    unsigned char *row;
    if (level) {
        if (donor[8] != 1 || donor[9] != 1) return 1;
        row = (unsigned char *)level_rows[index-1];
        for (unsigned i=0; i<sizeof(level_rows[0]); ++i) row[i] = donor[i];
        ((uint32_t *)row)[1]=index;
        row[8]=id;
        unsigned upgraded=index-gb_first(id);
        row[9]=1+upgraded;
        unsigned rank=upgraded ? gb_upgrade_index(id,1+upgraded) : 0;
        *(uint16_t *)(row+10)=upgraded ? improved[rank].raw : bows[id-1].raw;
        /* GU reads this signed byte for both equipment display and crit rolls. */
        row[13]=bows[id-1].affinity+GB_AFFINITY_BONUS;
        *(uint16_t *)(row+14)=upgraded ? improved[rank].power : bows[id-1].power;
        if (id==GB_HERMITAUR) row[12]=10*(1+upgraded);
        id=gb_family(id);
        /* GU shot IDs 1..5 Rapid, 6..10 Spread, 11..15 Pierce. */
        for (unsigned i=19; i<23; ++i) row[i]=gb_pierces(id) ? 15 : 1;
        /* Use GU inventory stacks, native X+A and stock consumption. Keep
           Power and Element at Lv1. The source family determines affinity
           for coatings, but the actual form determines elemental support. */
        row[23]=1; row[24]=0;
        row[25]=bows[gb_owner(index)-1].element!=0; row[26]=0;
        row[27]=1;
        /* Native GU coating slots 5 through 9: poison, paralysis, sleep, exhaust, blast. */
        for (unsigned coating=5; coating<=9; ++coating) row[23+coating]=1;
        if (id==GB_GLAVENUS || id==GB_BRACHYDIOS) row[23+9]=2;
        if (id==GB_ZINOGRE || id==GB_GENDROME || id==GB_MELYNX || id==GB_VESPERSTING) row[23+6]=2;
        if (id==GB_KUTKU || id==GB_HERMITAUR || id==GB_QUEENS_AEGIS) row[23+8]=2;
        if (id==GB_GARUGA || id==GB_RATHIAN) row[23+5]=2;
        if (id==GB_NIGHTWATCH || id==GB_FELYNE) row[23+7]=2; /* GU boosted Sleep Coating */
    } else {
        if (*(const uint16_t *)(donor+8) != 107) return 1;
        uint32_t vt = *(const uint32_t *)donor;
        if ((vt & 3) || vt < ff_main_base+0x1400008 || vt > ff_main_base+0x1800000-sizeof(virtuals)) return 1;
        const uint32_t *original = (void *)(uintptr_t)vt;
        if (original[6] < ff_main_base || original[6] >= ff_main_base+0x1400000) return 1;
        if (((unsigned (*)(const void *))(uintptr_t)original[6])(donor) != BOW_EQUIPMENT_TYPE) return 1;
        for (int i=0; i<92; ++i) virtuals[i] = original[i-2];
        virtuals[2+6] = (uintptr_t)equipment_type;
        virtuals[2+0x3c/4] = virtuals[2+0xbc/4] = (uintptr_t)weapon_name;
        virtuals[2+0x40/4] = virtuals[2+0xc0/4] = (uintptr_t)description;
        row = (unsigned char *)base_rows[id-1];
        for (unsigned i=0; i<sizeof(base_rows[0]); ++i) row[i] = donor[i];
        ((uint32_t *)row)[0]=(uintptr_t)(virtuals+2);
        ((uint32_t *)row)[1]=id;
        *(uint16_t *)(row+8)=bows[id-1].model;
        row[13]=gb_three_ranks(id) ? 3 : 1; row[14]=0;
        *(uint16_t *)(row+38)=gb_first(id);
        if (id!=GB_PETRIFIED) {
            row[15]=bows[id-1].rarity;
            ((uint32_t *)row)[4]=bows[id-1].price;
            row[21]=bows[id-1].element;
        }
        // GU stores five source levels, then five target base IDs. Each
        // evolution has its own model and element, so it starts at level 1.
        for (unsigned i=28;i<38;i++) row[i]=0;
        if (id<=GB_DIRECT) {
            row[28]=3; row[33]=GB_VOLTWING+id;
        } else if (id==GB_CHITINWEAVE) {
            row[28]=1; row[33]=GB_RAZORWEAVE;
        } else if (id==GB_RAZORWEAVE) {
            row[28]=row[29]=1;
            row[33]=GB_BASTIONWING; row[34]=GB_VOLTWING;
        } else if (id==GB_BASTIONWING) {
            row[28]=1; row[33]=GB_QUEENS_AEGIS;
        } else if (id==GB_VESPERSTING) {
            row[28]=3; row[33]=GB_GILDED_STING;
        }
    }
    regs[0] = (uintptr_t)row;
    return 1;
}

// The Bow actor loads the bow and its accessory into slots 7 and 8.
void ff_greatbow_models(uintptr_t hunter) {
    if (!hunter) return;
    uintptr_t info = *(uint32_t *)(hunter+0x13c4);
    if (!info || (*(uint16_t *)(info+0x1c)&31) != GB_EQUIPMENT_TYPE ||
        (unsigned)(*(uint16_t *)(info+0x1e)-1) >= GB_LAST || *(uint8_t *)(info+0x4d4) != 10) return;
    unsigned model=bows[*(uint16_t *)(info+0x1e)-1].model;
    typedef int (*SelectModel)(uintptr_t,unsigned,unsigned);
    SelectModel select = (SelectModel)(ff_main_base+0x2899fc);
    for (unsigned slot=7; slot<=8; ++slot) {
        uintptr_t part = *(uint32_t *)(hunter+0x2384+slot*4);
        if (part && *(uint32_t *)(part+0x1378)<=1 &&
            *(uint32_t *)(part+0x137c)!=model && *(uint32_t *)(part+0x1380)!=model)
            select(hunter,slot,model);
    }
}

