/* GPL-3.0-or-later. Exact-build additive equipment routes.
 * Class 11 is the actor implementation, not Tonfa's equipment identity.
 * All other input types take their original native path.
 */
.include "layout.inc"
.syntax unified
.arm
.text
.hidden _start
/* Recomp can move every subsdk away from main. Its loader adjusts the
 * external main pointer in .data, but cannot adjust a PC-difference literal. */
#ifdef GB_COMPACT_RESUME
/* Share the return sequence to stay within the resident code page budget.
 * Branch without linking. LR remains live, its stacked copy reserves the
 * destination PC slot. Preserve flags, including those used by menu filters. */
.Lresume_from_r0:
    ldr r12,1f
2:  ldr r12,[pc,r12]
    add r12,r12,r0
    str r12,[sp,#8]
    pop {r0,r12,pc}
1:  .word ff_main_base - (2b+8)
.macro ff_resume target
    push {r0,r12,lr}
    ldr r0,1f
    b .Lresume_from_r0
1:  .word \target
.endm
#else
.macro ff_resume target
    sub sp,sp,#12
    stm sp,{r0,r12}
    ldr r12,1f
2:  ldr r12,[pc,r12]
    ldr r0,3f
    add r12,r12,r0
    str r12,[sp,#8]
    pop {r0,r12,pc}
1:  .word ff_main_base - (2b+8)
3:  .word \target
.endm
#endif
.align 2
.global ff_class_tramp
.hidden ff_class_tramp
ff_class_tramp:
    push {r2,r3}
    mrs r2, apsr
    cmp r0,#25
    beq .Lclass_tonfa
    cmp r0,#26
    moveq r0,#10
    beq .Lclass_return
    msr APSR_nzcvqg,r2
    pop {r2,r3}
    ldr r1,.Lclass_original
    ff_resume 0xdaea8
.Lclass_tonfa:
    mov r0,#11
.Lclass_return:
    msr APSR_nzcvqg,r2
    pop {r2,r3}
    bx lr
.Lclass_original:
    .word FF_CLASS_LITERAL

/* The worn-slot table ends with Palico equipment. All hunter weapons go in
 * slot zero. Preserve NZCV and the original lookup for every existing type. */
.align 2
.global ff_worn_slot_tramp
.hidden ff_worn_slot_tramp
ff_worn_slot_tramp:
    push {r2,r3}
    mrs r2,apsr
    cmp r0,#25
    cmpne r0,#26
    moveq r0,#0
    ldrne r0,[r1,r0,lsl #2]
    msr APSR_nzcvqg,r2
    pop {r2,r3}
    bx lr

/* These unsigned range checks only distinguish hunter weapons from the
 * other categories. Subsequent record construction reloads the real type.
 * The upper bound must still exclude all three Palico types (22..24). */
.macro ff_forge_range name, reg, extra, bound, continuation
.global \name
.hidden \name
\name:
    cmp \reg,#(\extra+1)
    cmpne \reg,#\extra
    cmpne \reg,#\bound
    ff_resume \continuation
.endm
ff_forge_range ff_forge_box_tramp,r0,18,14,0x6fb244
ff_forge_range ff_forge_level_tramp,r2,18,14,0x6f95f0
ff_forge_range ff_forge_preview_tramp,r0,25,21,0x6fbf6c

/* The equipment viewer loads its left and right models from the actual
 * base row's model number after this range check. */
ff_forge_range ff_view_model_tramp,r0,18,14,0x2874d8
/* The model viewer keeps the equipment type at +0x48. Use the paired
 * display class for its scene, actor and two pose-table lookups. The
 * equipment record at 4adda4 still receives the actual type and model. */
.macro ff_preview_type name, reg, target
.global \name
.hidden \name
\name:
    push {r12}
    mrs r12,apsr
    ldr \reg,[r4,#0x48]
    cmp \reg,#25
    moveq \reg,#18
    cmp \reg,#26
    moveq \reg,#17
    msr APSR_nzcvqg,r12
    pop {r12}
    ff_resume \target
.endm
ff_preview_type ff_preview_scene,r1,0x4ad964
ff_preview_type ff_preview_pose,r0,0x4adc50
ff_preview_type ff_preview_offhand,r0,0x4adca0
ff_preview_type ff_preview_actor,r0,0x4addd4
/* The alternate viewer setup already saved the true type at sp+0x10
 * before deriving its actor class from this scratch register. */
.global ff_preview_setup
.hidden ff_preview_setup
ff_preview_setup:
    cmp r0,#25
    moveq r0,#18
    cmp r0,#26
    moveq r0,#17
    cmp r0,#6
    ff_resume 0x4af914

/* Lists, panels and equipment details share the same icon-only lookup.
 * The two reserved types never enter the forge, actor or save tables. */
.macro ff_load_icon base, kind
    cmp \kind,#FF_GAUNTLETS_TYPE
    moveq r0,#FF_GAUNTLETS_ICON
    beq 9f
    cmp \kind,#FF_SWITCH_BLADE_TYPE
    moveq r0,#FF_SWITCH_BLADE_ICON
    beq 9f
    cmp \kind,#26
    moveq r0,#123
    beq 9f
    cmp \kind,#25
    moveq r0,#122
    ldrbne r0,[\base,\kind]
9:
.endm
.macro ff_menu_icon name, base, kind, target
.global \name
.hidden \name
\name:
    push {r12}
    mrs r12,apsr
    ff_load_icon \base,\kind
    msr APSR_nzcvqg,r12
    pop {r12}
    ff_resume \target
.endm
ff_menu_icon ff_list_icon_tramp,r1,r0,0x6f8868
ff_menu_icon ff_item_list_icon,r1,r0,0x6eb810
ff_menu_icon ff_item_detail_icon,r0,r1,0x6fe3e0
ff_menu_icon ff_shop_row_icon,r1,r0,0x700614
ff_menu_icon ff_shop_panel_icon,r1,r0,0x7017a0
ff_menu_icon ff_shop_detail_icon,r1,r0,0x7029ec
ff_menu_icon ff_shop_item_icon,r1,r0,0x70b2b8

/* Weapon and comparison pages dispatch on the packed type minus seven.
 * Preserve item identity for stats, including its dedicated icon. */
/* The page counter and page renderer filter the two equipment records
 * independently. Apply the same Tonfa exception in both paths. */
ff_forge_range ff_count_first_weapon,r0,18,14,0x57ea10
ff_forge_range ff_count_first_category,r1,18,17,0x57ea58
ff_forge_range ff_count_second_weapon,r0,18,14,0x57eaf8
ff_forge_range ff_count_second_category,r7,18,17,0x57eb40
ff_forge_range ff_detail_page_tramp,r1,18,14,0x57f1b8
ff_forge_range ff_detail_filter_tramp,r0,18,14,0x57eed8
ff_forge_range ff_compare_filter_tramp,r0,18,14,0x57f004
ff_forge_range ff_detail_category_tramp,r2,18,17,0x57ef24
ff_forge_range ff_compare_category_tramp,r7,18,17,0x57f054
/* Only the sprite dispatch accepts the new IDs. Leave the real page
 * filters above unchanged until the weapons have equipment records. */
.global ff_icon_range_tramp
.hidden ff_icon_range_tramp
ff_icon_range_tramp:
    cmp r0,#FF_GAUNTLETS_TYPE
    cmpne r0,#FF_SWITCH_BLADE_TYPE
    cmpne r0,#26
    cmpne r0,#25
    cmpne r0,#21
    ff_resume 0x56eb8c
.global ff_equipment_icon
.hidden ff_equipment_icon
ff_equipment_icon:
    ff_load_icon r0,r1
    bx lr

/* Pixel bounds in GU's 512 x 1024 equipment atlas. */
.global ff_icon_rect
.hidden ff_icon_rect
ff_icon_rect:
    cmp r1,#1
    bhi .Lstock_icon_rect
    cmp r2,#FF_GAUNTLETS_ICON
    adreq r0,.Lgauntlets_icon_bounds
    beq .Lread_icon_rect
    cmp r2,#FF_SWITCH_BLADE_ICON
    adreq r0,.Lswitch_blade_icon_bounds
    beq .Lread_icon_rect
    cmp r2,#122
    adreq r0,.Ltonfa_icon_bounds
    beq .Lread_icon_rect
    cmp r2,#123
    bne .Lstock_icon_rect
    adr r0,.Lgreatbow_icon_bounds
.Lread_icon_rect:
    add r0,r0,r1,lsl #4
    push {r4,r5}
    ldm r0,{r0,r2,r4,r5}
    stm r3,{r0,r2,r4,r5}
    pop {r4,r5}
    bx lr
.Lstock_icon_rect:
    cmp r1,#0x16
    ff_resume 0x56091c
.Ltonfa_icon_bounds:
    .float 320,80,352,112
    .float 464,80,512,128
.Lgreatbow_icon_bounds:
    .float 352,64,384,96
    .float 352,976,400,1024
.Lgauntlets_icon_bounds:
    ff_gauntlets_bounds
.Lswitch_blade_icon_bounds:
    ff_switch_blade_bounds

/* The forge stores its list model at shop+0x2d50. Type+2 is a GUI
 * selector: for type 25 that collides with the Palico scrap header.
 * Use the paired weapon selector while retaining the actual recipe type. */
.global ff_forge_panel_tramp
.hidden ff_forge_panel_tramp
ff_forge_panel_tramp:
    push {r2,r3,r12}
    mrs r12,apsr
    ldr r3,.Lpanel_cell
.Lpanel_pc:
    add r3,pc,r3
    cmp r6,#25
    cmpne r6,#26
    movw r2,#0x2d50
    addeq r2,r0,r2
    movne r2,#0
    str r2,[r3]
    add r1,r6,#2
    moveq r1,#20
    cmp r6,#26
    moveq r1,#19
    msr APSR_nzcvqg,r12
    pop {r2,r3,r12}
    ff_resume 0x6f867c
.Lpanel_cell: .word .Ltonfa_panel-(.Lpanel_pc+8)

/* Draw a literal using the same panel's native string renderer. The
 * recorded model and the live category must both identify this forge. */
.global ff_forge_header_tramp
.hidden ff_forge_header_tramp
ff_forge_header_tramp:
    push {r4,r12}
    mrs r12,apsr
    ldr r4,.Lheader_cell
.Lheader_pc:
    ldr r4,[pc,r4]
    ldr r0,[r8,#0x50]
    cmp r4,r0
    bne .Lnormal_title
    movw r4,#0x2cf4
    ldrh r4,[r0,-r4]
    cmp r4,#26
    beq .Lbow_header
    cmp r4,#25
    bne .Lnormal_title
    ldrb r4,[r0,#13]
    cmp r4,#20
    bne .Lnormal_title
    adr r3,.Ltonfa_title
    b .Lcustom_header
.Lbow_header:
    ldrb r4,[r0,#13]
    cmp r4,#19
    bne .Lnormal_title
    adr r3,.Lgreatbow_title
.Lcustom_header:
    msr APSR_nzcvqg,r12
    pop {r4,r12}
    mov r0,r8
    mov r1,#5
    mov r2,#1
    push {r4,lr}
    ldr r4,.Ltitle_main
.Ltitle_pc:
    ldr r4,[pc,r4]
    ldr lr,.Ldraw_string
    add r4,r4,lr
    blx r4
    pop {r4,lr}
    ff_resume 0x58b9e4
.Lnormal_title:
    msr APSR_nzcvqg,r12
    pop {r4,r12}
    mov r0,r8
    ff_resume 0x58b9dc
.Ltitle_main: .word ff_main_base-(.Ltitle_pc+8)
.Lheader_cell: .word .Ltonfa_panel-(.Lheader_pc+8)
.Ldraw_string: .word 0x56ea08
.Lgreatbow_title: .asciz "Greatbow"
.Ltonfa_title: .asciz "Tonfa"
.align 2
.bss
.align 2
.Ltonfa_panel: .space 4
.text

/* Both callers hold a masked, five-bit equipment type. Translate only the
 * local classification index. The equipment record itself stays type 25. */
.align 2
.global ff_record_kind_tramp
.hidden ff_record_kind_tramp
ff_record_kind_tramp:
    cmp r0,#25
    moveq r0,#18
    cmp r0,#26
    moveq r0,#17
    sub r0,r0,#7
    ff_resume 0x26ee7c  /* native cmp replaces flags */

.align 2
.global ff_slot_kind_tramp
.hidden ff_slot_kind_tramp
ff_slot_kind_tramp:
    cmp r5,#25
    moveq r5,#18
    cmp r5,#26
    moveq r5,#17
    mov r0,r5
    ff_resume 0x145b78  /* table lookup, followed by native cmp */

.align 2
.global ff_info_tramp
.hidden ff_info_tramp
ff_info_tramp:
    push {r1,r2}
    mrs r1,apsr
    cmp r0,#25
    moveq r0,#18
    cmp r0,#26
    moveq r0,#17
    msr APSR_nzcvqg,r1
    pop {r1,r2}
    sub r0,r0,#7
    ff_resume 0x3c1834

/* Preserve the interrupted integer/VFP state around the C provider. Same
 * register-frame ABI as the reviewed MS hooks. Handling a row returns to the
 * original caller; fall-through executes the displaced prologue exactly once.
 */
.macro ff_restore
    vpop {d16-d31}
    vpop {d0-d15}
    pop {r0,r12}
    vmsr fpscr,r0
    msr APSR_nzcvqg,r12
    pop {r0-r5,r12,lr}
.endm
.align 2
.global ff_entry_tramp
.hidden ff_entry_tramp
.hidden ff_native_entry_c
ff_entry_tramp:
    push {r0-r5,r12,lr}
    mrs r12,apsr
    vmrs r0,fpscr
    push {r0,r12}
    vpush {d0-d15}
    vpush {d16-d31}
    add r0,sp,#264
    bl ff_native_entry_c
    cmp r0,#0
    bne .Lentry_handled
    ff_restore
    push {r4,r5,r11,lr}
    ff_resume 0x13f064
.Lentry_handled:
    ff_restore
    bx lr

/* The equipment model selector dispatches on a zero-based packed type.
 * Select the DB visual method locally. Its base lookup receives type 25. */
.align 2
.global ff_visual_kind_tramp
.hidden ff_visual_kind_tramp
ff_visual_kind_tramp:
    cmp r0,#25
    moveq r0,#18
    cmp r0,#26
    moveq r0,#17
    sub r0,r0,#1
    ff_resume 0xdb40c

/* The following bounded getter accepts 1..25 and forwards the real type. */
.align 2
.global ff_record_range_tramp
.hidden ff_record_range_tramp
ff_record_range_tramp:
    cmp r2,#25
    ff_resume 0x13f04c

/* The raw attack getter rejects equipment outside 7..21 before reading
 * the weapon level. Only its local range index changes for the starter. */
.align 2
.global ff_attack_kind_tramp
.hidden ff_attack_kind_tramp
ff_attack_kind_tramp:
    cmp r0,#25
    moveq r0,#18
    cmp r0,#26
    moveq r0,#17
    sub r0,r0,#7
    ff_resume 0xdb7f8


/* Preserve the caller's full scalar and floating-point state around the
 * supplemental hit calculation. Only s24, an elemental subtotal, may change. */
.macro ff_element_call system, monster, meat
    push {r0-r3,r12,lr}
    mrs r0,apsr
    vmrs r1,fpscr
    push {r0,r1}
    vpush {d0-d7}
    vpush {d16-d31}
    mov r0,\system
    mov r1,r6
    mov r2,\monster
    mov r3,\meat
    bl ff_element_hit
    cmp r0,#0
    beq 6f
    vmov s0,r0
    vadd.f32 s24,s24,s0
6:  vpop {d16-d31}
    vpop {d0-d7}
    pop {r0,r1}
    vmsr fpscr,r1
    msr APSR_nzcvqg,r0
    pop {r0-r3,r12,lr}
.endm

.align 2
.global ff_element_hit_tramp
.hidden ff_element_hit_tramp
ff_element_hit_tramp:
    ff_element_call r8,r9,r11
    vldr s17,[sp,#0x50]
    ff_resume 0x173edc

.align 2
.global ff_hunter_element_tramp
.hidden ff_hunter_element_tramp
ff_hunter_element_tramp:
    push {r10,r12}
    ldr r10,[sp,#0x40]
    ff_element_call r4,r9,r10
    pop {r10,r12}
    vldr s30,[sp,#0x50]
    ff_resume 0x177090

.align 2
.global ff_model_file_tramp
.hidden ff_model_file_tramp
ff_model_file_tramp:
    beq 8f
    add r0,r0,r4
    push {r1-r3,r12}
    mrs r12,apsr
    cmp r6,#11
    bne 7f
    cmp r4,#200
    blo 7f
    push {r0,r12}
    mov r0,r4
    mov r1,r5
    bl ff_model_file
    cmp r0,#0
    pop {r2,r12}
    moveq r0,r2
7:  msr APSR_nzcvqg,r12
    pop {r1-r3,r12}
8:  ff_resume 0x286c0c

.global ff_greatbow_parts_update
.hidden ff_greatbow_parts_update
ff_greatbow_parts_update:
    push {r0-r3,r12,lr}
    vpush {d0-d7}
    bl ff_greatbow_models
    ldr r0,[sp,#64]
    bl ff_greatbow_tick
    vpop {d0-d7}
    pop {r0-r3,r12,lr}
    push {r4-r11,lr}
    ff_resume 0x288958

.macro ff_bow_accessor name, target
.global \name
.hidden \name
\name:
    cmp r0,#26
    cmpne r0,#17
    ff_resume \target
.endm
/* Element and power use a stock weapon-type bitmask before fetching the
 * real equipment record. Use the Bow bit only for that classification. */
.macro ff_bow_element name, target
.global \name
.hidden \name
\name:
    cmp r0,#26
    moveq r0,#17
    cmp r0,#22
    ff_resume \target
.endm
ff_bow_element ff_greatbow_element,0xdb9a0
ff_bow_element ff_greatbow_power,0xdba74
ff_bow_accessor ff_bow_arc,0xdc894
ff_bow_accessor ff_bow_charge,0xdc904
ff_bow_accessor ff_bow_pattern,0xdc978
ff_bow_accessor ff_bow_coating,0xdc9f0

/* Slot 191 is the last bit of the six-word Hunter Art bitset. The
 * native list allocates 191 words and fills at most 190 (IDs 1..190).
 * Determine eligibility from the actual equipment, since GU reports
 * Bow for both classes. Never grant the unlock in the save bitset. */
.equ IRONROOT,191
.Lwears_greatbow:
    ldr r0,1f
2:  ldr r0,[pc,r0]
    ldr r1,3f
    ldr r0,[r0,r1]
    cmp r0,#0
    ldrne r0,[r0,#28]
    cmp r0,#0
    movw r1,#0x13c4
    ldrne r0,[r0,r1]
    cmp r0,#0
.Lart_from_info:
    mov r1,r2
    b ff_gb_art_allowed
1:  .word ff_main_base - (2b+8)
3:  .word 0x1885b58

.global ff_art_eligible
.hidden ff_art_eligible
ff_art_eligible:
    sub r0,r2,#71
    cmp r0,#9
    blo .Lgreatbow_eligible
    cmp r2,#IRONROOT
    bne 1f
.Lgreatbow_eligible:
    /* The load-time validator runs before slot 0 is published.
       Its r4 already addresses this hunter's equipment pointer. */
    ldr r0,2f
3:  ldr r0,[pc,r0]
    sub r0,lr,r0
    ldr r3,4f
    sub r0,r0,r3
    cmp r0,#0
    cmpne r0,#0x60
    cmpne r0,#0xc0
    bne 5f
    ldr r0,[r4]
    cmp r0,#0
    b .Lart_from_info
2:  .word ff_main_base - (3b+8)
4:  .word 0x286354
5:  cmp r1,#10
    beq .Lwears_greatbow
    mov r0,#0
    bx lr
1:  mov r0,#255
    ff_resume 0x27784c

.global ff_art_unlocked
.hidden ff_art_unlocked
ff_art_unlocked:
    sub r2,r1,#71
    cmp r2,#9
    blo .Lgb_unlock
    cmp r1,#IRONROOT
    beq .Lgb_unlock
    lsr r2,r1,#5
    ff_resume 0x524044
.Lgb_unlock:
    mov r2,r1
    b .Lwears_greatbow

/* Reuse Castle Walls' native animation, audio and defense effect.
 * Keep Ironroot's separate display ID and charge cost. */
.global ff_art_resource
.hidden ff_art_resource
ff_art_resource:
    sub r1,r7,#71
    cmp r1,#9
    movlo r1,#250  /* 0x77 + Triple Volley I, native Bow Art bank */
    blo .Lart_bank
    cmp r7,#IRONROOT
    moveq r1,#(0x77+8)
    addne r1,r7,#0x77
.Lart_bank:
    ff_resume 0x287950

/* The Art detail panel derives a weapon from the retail Art ID range.
 * Replace only its formatted weapon-name argument, preserving the original
 * localized "Only" template and all other Art names. */
.global ff_gb_art_label
.hidden ff_gb_art_label
ff_gb_art_label:
    ldr r1,[r4,#0x50]
    cmp r1,#IRONROOT
    beq .Lgb_art_title
    sub r1,r1,#71
    cmp r1,#9
    bhs .Lgb_art_store
.Lgb_art_title:
    adr r0,.Lgb_art_name
.Lgb_art_store:
    str r0,[sp]
    ff_resume 0x639824
.Lgb_art_name:
    .asciz "Greatbow"
.align 2

.global ff_greatbow_action_entry
.hidden ff_greatbow_action_entry
ff_greatbow_action_entry:
    push {r0-r3,r12,lr}
    vpush {d0-d7}
    bl ff_greatbow_action
    cmn r0,#1
    bne .Lgreatbow_commit
    vpop {d0-d7}
    pop {r0-r3,r12,lr}
    bx lr
.Lgreatbow_commit:
    str r0,[sp,#72]
    vpop {d0-d7}
    pop {r0-r3,r12,lr}
    push {r4-r10,lr}
    ff_resume 0x2ab674

.global ff_greatbow_hit_entry
.hidden ff_greatbow_hit_entry
ff_greatbow_hit_entry:
    push {r0-r3,r12,lr}
    vpush {d0-d7}
    mov r0,r1
    mov r1,r2
    bl ff_greatbow_contact
    vpop {d0-d7}
    pop {r0-r3,r12,lr}
    push {r4-r8,lr}
    ff_resume 0x17096c


.global ff_gb_pattern_entry
.hidden ff_gb_pattern_entry
ff_gb_pattern_entry:
    mov r6,r1
    push {r0-r3,r12,lr}
    vpush {d0-d7}
    mov r0,r6
    bl ff_gb_pattern
    vpop {d0-d7}
    pop {r0-r3,r12,lr}
    ff_resume 0x4784d4

.global ff_greatbow_arrow_init
.hidden ff_greatbow_arrow_init
ff_greatbow_arrow_init:
    push {r0-r3,r12,lr}
    vpush {d0-d7}
    mov r0,r5
    bl ff_greatbow_arrow
    vpop {d0-d7}
    pop {r0-r3,r12,lr}
    ldrb r1,[r6,#0x20]
    ff_resume 0x479254

.global ff_greatbow_affinity
.hidden ff_greatbow_affinity
ff_greatbow_affinity:
    cmp r0,#26
    moveq r0,#17
    sub r0,r0,#7
    ff_resume 0xdb8a4

.global ff_greatbow_joint_scale
.hidden ff_greatbow_joint_scale
ff_greatbow_joint_scale:
    push {r0-r3,r12,lr}
    vpush {d0-d7}
    mov r0,r4
    bl ff_greatbow_part_scale
    str r0,[sp,#68]
    vpop {d0-d7}
    pop {r0-r3,r12,lr}
    str r1,[r4,#0x60]
    ff_resume 0x308668

.global ff_greatbow_aim_streak_entry
.hidden ff_greatbow_aim_streak_entry
ff_greatbow_aim_streak_entry:
    push {r4,r5,fp,lr}
    mov r4,r0
    bl ff_greatbow_aim_streak
    ff_resume 0x4322c

.global ff_greatbow_arrow_pose
.hidden ff_greatbow_arrow_pose
ff_greatbow_arrow_pose:
    /* The preceding BLX ends the volatile register lifetimes. GU keeps
       the model in r4 and has already saved its return address. */
    mov r0,r4
    bl ff_greatbow_arrow_model
    ldr r0,[r4]
    ff_resume 0x45404
.global ff_greatbow_grip_entry
.hidden ff_greatbow_grip_entry
ff_greatbow_grip_entry:
    push {r0-r3,r12,lr}
    vpush {d0-d7}
    mov r0,r4
    mov r1,r5
    bl ff_greatbow_plant_grip
    vpop {d0-d7}
    pop {r0-r3,r12,lr}
    movw r0,#0x13d8
    ff_resume 0x30785c

/* Take GU's own zero-displacement path. Its post-movement and collision
 * bookkeeping still run; the pose and its attached bow keep their anchor. */
.global ff_greatbow_displacement
.hidden ff_greatbow_displacement
ff_greatbow_displacement:
    push {r0-r3,r12,lr}
    vpush {d0-d7}
    mov r0,r4
    bl ff_greatbow_root_locked
    cmp r0,#0
    vpop {d0-d7}
    pop {r0-r3,r12,lr}
    beq .Lnormal_displacement
    ff_resume 0x29c3c0
.Lnormal_displacement:
    movw r0,#0x3274
    ff_resume 0x29c378

/* Store the real terrain probe for GU's other users. While the feet are
 * planted, keep the actor's height rather than rounding it to the terrain
 * sample again. Preserve the caller's probe-result flags for its branch. */
.global ff_greatbow_ground_height
.hidden ff_greatbow_ground_height
ff_greatbow_ground_height:
    movw r0,#0x2505
    push {r0-r3,r12,lr}
    mrs r12,apsr
    push {r4,r12}
    vpush {d0-d7}
    mov r0,r4
    bl ff_greatbow_root_locked
    cmp r0,#0
    ldrne r1,[r4,#0x44]
    strne r1,[sp,#76]
    vpop {d0-d7}
    pop {r4,r12}
    msr APSR_nzcvqg,r12
    pop {r0-r3,r12,lr}
    ff_resume 0x2e85c0



