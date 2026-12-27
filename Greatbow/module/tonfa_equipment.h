/* GPL-3.0-or-later. Development equipment provider, not installed game hooks. */
#pragma once
#include <stdint.h>

/* Equipment 22..24 belongs to Palicoes. Class 15 belongs to Prowler.
 * These are project-local reservations, not evidence of native registration.
 * The native actor remains Dual Blades (11); never index its tables with 16.
 */
enum { FF_TONFA_TYPE = 25, FF_TONFA_CATEGORY = 16,
       FF_TONFA_ACTOR_CLASS = 11, FF_TONFA_STARTER = 1,
       FF_TONFA_LEVELS = 7, FF_BASE_BYTES = 40, FF_LEVEL_BYTES = 24 };

/* Addresses are guest ARM32 addresses even when this code is tested on x64. */
typedef struct {
    uint8_t base[FF_BASE_BYTES];
    uint8_t levels[FF_TONFA_LEVELS][FF_LEVEL_BYTES];
    uint32_t ready;
} FF_TonfaEquipment;

/* Each donor is a decoded runtime row for Petrified Daggers (type 18, ID 1).
 * The caller supplies a private base vtable with type/name/description/level
 * offset virtuals implemented. It must not patch the original DB vtable.
 * Both vtables must be nonzero aligned guest addresses. False leaves dst intact.
 */
int ff_tonfa_equipment_init(FF_TonfaEquipment *dst, const uint8_t *base,
                          const uint8_t *levels, uint32_t base_vtable,
                          uint32_t level_vtable);

/* 0 = another provider owns this type; 1 = ours, including a rejected ID.
 * No fall-through for an invalid Tonfa ID: it must never resolve as native DB.
 */
int ff_tonfa_base_get(FF_TonfaEquipment *state, uint32_t type, uint32_t id,
                     const uint8_t **out);
int ff_tonfa_level_get(FF_TonfaEquipment *state, uint32_t type, uint32_t index,
                      const uint8_t **out);
int ff_tonfa_identity(uint32_t type, uint32_t id, uint32_t level);

extern const char ff_tonfa_starter_name[];
extern const char ff_tonfa_starter_description[];
