; Vimana 3.15B5 cold foreground helpers. See docs/page-development.md.
%ifndef MPC60_B5_UI_INC
%define MPC60_B5_UI_INC

MPC60_KEY_MAIN  equ 4Dh
MPC60_KEY_SOFT1 equ 78h
MPC60_KEY_SOFT2 equ 79h
MPC60_KEY_SOFT3 equ 7Ah
MPC60_KEY_SOFT4 equ 75h
MPC60_KEY_PLUS  equ 2Bh
MPC60_KEY_MINUS equ 2Dh

; Pair at the page boundary, after cleaning up any local pushes or resources.
%macro mpc60_page_enter 0
    pusha
    push es
%endmacro

%macro mpc60_clear_text 0
    mov ax, 1
    int 43h
%endmacro

; Jump to the empty branch or return the decoded key in AL.
%macro mpc60_read_key 1
    cmp word [01BEh], 0
    je %1
    call 0E5C1h:000Ah
%endmacro

; Emit once, outside the main flow. BX: row in BH, column in BL.
; CS:SI points to a zero-terminated string.
%macro mpc60_define_text_line 0
mpc60_text_line:
    mov ax, 3
    int 43h
    push cs
    push si
    call 0C5D8h:0059h
    add sp, 4
    ret
%endmacro

; Return the current native 100 Hz clock (modulo 65536) in AX.
%macro mpc60_read_firmware_ticks 0
    mov ax, [0A8EFh]
%endmacro

; Read the native parser's latest Pad ordinal into AL without consuming it.
; The result is a snapshot, with no validity signal for the first observation.
%macro mpc60_read_last_pad_ordinal 0
    mov al, [3FE8h]
%endmacro

; Caller has restored the original foreground register frame.
%macro mpc60_resume_native_boot 0
    cli
    mov word [59ACh], 0FFFEh
    sti
    jmp 0EAE5h:0072h
%endmacro

; Cold handoff with the original lease retained until reboot.
; Finish graphics/audio and restore the saved foreground frame first.
%macro mpc60_resume_native_boot_resident 0
    jmp 0EAE5h:0072h
%endmacro

%macro mpc60_page_leave 0
    pop es
    popa
    mpc60_resume_native_boot
%endmacro

%macro mpc60_page_leave_resident 0
    pop es
    popa
    mpc60_resume_native_boot_resident
%endmacro

%endif
