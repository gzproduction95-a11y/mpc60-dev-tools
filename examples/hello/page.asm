; Foreground on the original startup stack after the boot tail restores IRQs.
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
    mov bx, 0200h
    mov si, idle-entry
    call mpc60_text_line
    mpc60_read_firmware_ticks
    mov [cs:start_tick-entry], ax

wait_key:
    mpc60_read_firmware_ticks
    sub ax, [cs:start_tick-entry]
    cmp ax, 3000
    jae exit_page
    mpc60_read_key sleep
    cmp al, MPC60_KEY_MAIN                     ; decoded MAIN SCREEN
    je exit_page
    cmp al, MPC60_KEY_SOFT1                     ; decoded soft key 1
    jne wait_key
    mov bx, 0200h
    mov si, received-entry
    call mpc60_text_line
    jmp wait_key
sleep:
    hlt
    jmp wait_key

exit_page:
    mpc60_clear_text
    mpc60_page_leave

mpc60_define_text_line

title:      db "HELLO MPC60", 0
directions: db "SOFT 1: TEST   MAIN SCREEN: EXIT", 0
idle:       db "WAITING FOR SOFT 1", 0
received:   db "SOFT 1 RECEIVED   ", 0
start_tick: dw 0
