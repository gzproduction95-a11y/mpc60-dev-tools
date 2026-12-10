; Observe delivered wheel and +/- codes on the stock key queue.
bits 16
cpu 186
org 0
%include "b5_ui.inc"

entry:
    mpc60_page_enter
    mpc60_clear_text
    xor bx, bx
    mov si, title-entry
    call mpc60_text_line
    mov bx, 0100h
    mov si, directions-entry
    call mpc60_text_line
    mpc60_read_last_pad_ordinal
    mov [cs:last_pad-entry], al

wait_key:
    mpc60_read_last_pad_ordinal
    cmp al, [cs:last_pad-entry]
    je read_key
    cmp al, 16
    jae read_key
    mov [cs:last_pad-entry], al
    xor ah, ah
    mov bx, ax
    mov al, [cs:hex_digit-entry+bx]
    mov [cs:pad_ordinal-entry+1], al
    mov bx, 0300h
    mov si, pad_message-entry
    call mpc60_text_line
read_key:
    mpc60_read_key sleep
    cmp al, MPC60_KEY_MAIN
    je exit_page
    mov si, soft1-entry
    cmp al, MPC60_KEY_SOFT1
    je show
    mov si, plus-entry
    cmp al, MPC60_KEY_PLUS
    je show
    mov si, minus-entry
    cmp al, MPC60_KEY_MINUS
    jne wait_key
show:
    mov bx, 0200h
    call mpc60_text_line
    jmp wait_key
sleep:
    hlt
    jmp wait_key

exit_page:
    mpc60_clear_text
    mpc60_page_leave

mpc60_define_text_line

title:      db "MPC60 INPUT MONITOR", 0
directions: db "TURN WHEEL             MAIN SCREEN: EXIT", 0
soft1:      db "SOFT 1 RECEIVED                         ", 0
plus:       db "WHEEL OR PLUS/MINUS: PLUS               ", 0
minus:      db "WHEEL OR PLUS/MINUS: MINUS              ", 0
pad_message: db "PAD ORDINAL: "
pad_ordinal: db "0?", 0
hex_digit:   db "0123456789ABCDEF"
last_pad:    db 0
