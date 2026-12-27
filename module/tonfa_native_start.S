/* GPL-3.0-or-later. Third-module header; all addresses relocated by rtld.
 * Generated layout.inc supplies the exact previous callback offsets.
 */
.include "layout.inc"
.syntax unified
.arm
.section .text.crt0,"ax"
.global _start
.hidden _start
_start:
    b 1f
    .word .Lmod0 - _start
1:  bx lr
.align 2
.Lmod0:
    .ascii "MOD0"
    .word _DYNAMIC - .Lmod0
    .word __bss_start - .Lmod0
    .word __bss_end - .Lmod0
    .word 0
    .word 0
    .word __module_object - .Lmod0
.section .data,"aw"
.align 2
.global ff_main_base
.hidden ff_main_base
ff_main_base:
    .word _start - FF_MAIN_GAP
/* Recomp moves both adjacent mod modules together. An external data
 * relocation here resolves to the unmoved guest layout. Branch relative
 * to this module's real entry instead, retaining the caller's LR. */
.section .text.crt0,"ax"
.global ff_previous_base
.hidden ff_previous_base
ff_previous_base:
    b _start - FF_MS_SPAN + FF_PREVIOUS_BASE
.global ff_previous_level
.hidden ff_previous_level
ff_previous_level:
    b _start - FF_MS_SPAN + FF_PREVIOUS_LEVEL

.macro previous name, offset
.global \name
.hidden \name
\name:
    b _start - FF_MS_SPAN + \offset
.endm
previous ff_previous_text, FF_PREVIOUS_TEXT
previous ff_previous_create, 0x4ae0
previous ff_previous_process, 0x4af8
previous ff_previous_count, 0x4b10

previous ff_previous_file, FF_PREVIOUS_FILE
