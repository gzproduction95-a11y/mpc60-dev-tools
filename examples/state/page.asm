; Inspect the stock Program pool without selecting or modifying a slot.
bits 16
cpu 186
org 0
%include "b5_ui.inc"
%include "b5_state.inc"

entry:
    mpc60_page_enter
    mpc60_clear_text
    xor bx, bx
    mov si, title-entry
    call mpc60_text_line
    xor ax, ax
    call mpc60_program_slot
    jc bad
    cmp ax, 5444h
    jne bad
    mov ax, 7
    call mpc60_program_slot
    jc bad
    cmp ax, 88B6h
    jne bad
    mov ax, 8
    call mpc60_program_slot
    jnc bad
    test ax, ax
    jnz bad
    mov ax, -1
    call mpc60_program_slot
    jnc bad
    test dx, dx
    jnz bad
    mpc60_read_sequence_clock
    mov [cs:sequence_tick-entry], ax
    mov [cs:sequence_tick-entry+2], dx
    mov si, good-entry
    jmp show
bad:
    mov si, failed-entry
show:
    mov bx, 0200h
    call mpc60_text_line
wait_key:
    mpc60_read_key sleep
    cmp al, MPC60_KEY_MAIN
    je exit_page
    jmp wait_key
sleep:
    hlt
    jmp wait_key
exit_page:
    mpc60_clear_text
    mpc60_page_leave

mpc60_define_text_line
mpc60_define_program_lookup

title:         db "MPC60 STATE INSPECTOR", 0
good:          db "PROGRAM SLOTS AND BOUNDS OK", 0
failed:        db "PROGRAM QUERY FAILED", 0
sequence_tick: dd 0
