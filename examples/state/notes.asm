; Read-only Program Note lookup example and bounds check.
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
    mov bx, 35
    call mpc60_program_note
    jc bad
    cmp dx, 177Ah
    jne bad
    cmp ax, 5482h
    jne bad
    cmp bx, 35
    jne bad
    mov es, dx
    mov si, ax
    cmp byte [es:si], 0FFh       ; no Sound assigned to the default cold Note
    jne bad

    mov ax, 7
    mov bx, 98
    call mpc60_program_note
    jc bad
    cmp dx, 177Ah
    jne bad
    cmp ax, 8EDCh
    jne bad
    cmp bx, 98
    jne bad
    mov es, dx
    mov si, ax
    cmp byte [es:si], 0FFh
    jne bad

    xor ax, ax
    mov bx, 34
    call mpc60_program_note
    jnc bad
    or ax, dx
    jnz bad
    xor ax, ax
    mov bx, 99
    call mpc60_program_note
    jnc bad
    or ax, dx
    jnz bad
    mov ax, 8
    mov bx, 35
    call mpc60_program_note
    jnc bad
    or ax, dx
    jnz bad
    mov ax, -1
    call mpc60_program_note
    jnc bad
    or ax, dx
    jnz bad
    xor ax, ax
    xor bx, bx
    call mpc60_program_pad_note
    jc bad
    cmp ax, 37
    jne bad
    mov ax, 7
    mov bx, 63
    call mpc60_program_pad_note
    jc bad
    cmp ax, 98
    jne bad
    mov ax, 7
    mov bx, 64
    call mpc60_program_pad_note
    jnc bad
    test ax, ax
    jnz bad
    mov ax, 8
    xor bx, bx
    call mpc60_program_pad_note
    jnc bad
    test ax, ax
    jnz bad

    mov bx, 0400h
    mov si, pads_ok-entry
    call mpc60_text_line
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
mpc60_define_program_note_lookup
mpc60_define_program_pad_lookup

title:  db "MPC60 PROGRAM NOTES", 0
good:   db "PROGRAM NOTE BOUNDS OK", 0
failed: db "PROGRAM NOTE CHECK FAILED", 0
pads_ok: db "PROGRAM PAD BOUNDS OK", 0
