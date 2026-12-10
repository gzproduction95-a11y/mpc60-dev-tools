; Keep a small cold-start payload reserved across native startup.
bits 16
cpu 186
org 0
%include "b5_ui.inc"

RESIDENT_RECORD equ 0200h

entry:
    mpc60_page_enter
    mpc60_clear_text
    xor bx, bx
    mov si, title-entry
    call mpc60_text_line
    mov bx, 0200h
    mov si, ready-entry
    call mpc60_text_line
    push ds
    push cs
    pop ds
    push cs
    pop es
    mov si, marker-entry
    mov di, RESIDENT_RECORD
    mov cx, marker_end-marker
    cld
    rep movsb
    pop ds

wait_key:
    mpc60_read_key sleep
    cmp al, MPC60_KEY_MAIN
    je exit_page
    cmp al, MPC60_KEY_SOFT1
    jne wait_key
    mov bx, 0200h
    mov si, armed-entry
    call mpc60_text_line
    jmp wait_key
sleep:
    hlt
    jmp wait_key

exit_page:
    mpc60_clear_text
    mpc60_page_leave_resident

mpc60_define_text_line

title:      db "MPC60 RESIDENT", 0
ready:      db "WAITING FOR SOFT 1", 0
armed:      db "SOFT 1 RECEIVED   ", 0
marker:     db "M60RESIDENT V1"
marker_end:
%if ($-$$) > RESIDENT_RECORD
    %error "Resident marker storage overlaps page code"
%endif
