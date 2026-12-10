; Stock B5 240 x 64 graphics with an exclusive 3 KiB cold-page lease.
bits 16
cpu 186
org 0
%include "b5_ui.inc"
%include "b5_graphics.inc"

entry:
    mpc60_page_enter
    call mpc60_graphics_begin
    jc exit_page

    ; Draw two horizontal lines and two six-pixel-tall blocks.
    push cs
    pop es
    mov di, MPC60_BITMAP_OFFSET + 2 * 30
    mov al, 0FFh
    mov cx, 30
    rep stosb
    mov di, MPC60_BITMAP_OFFSET + 61 * 30
    mov cx, 30
    rep stosb
    mov di, MPC60_BITMAP_OFFSET + 18 * 30 + 3
    mov cx, 6
.row:
    mov word [es:di], 0FFFFh
    mov word [es:di+18], 0FFFFh
    add di, 30
    loop .row
    call mpc60_graphics_present
    mpc60_read_last_pad_ordinal
    mov [cs:last_pad-entry], al

wait_key:
    mpc60_read_last_pad_ordinal
    cmp al, [cs:last_pad-entry]
    je read_key
    mov [cs:last_pad-entry], al
    push cs
    pop es
    mov di, MPC60_BITMAP_OFFSET+32*30+3
    mov cx, 6
.mark_pad:
    mov word [es:di], 0FFFFh
    add di, 30
    loop .mark_pad
    call mpc60_graphics_present
read_key:
    mpc60_read_key sleep
    cmp al, MPC60_KEY_MAIN
    je leave_graphics
    cmp al, MPC60_KEY_PLUS
    je wheel_plus
    cmp al, MPC60_KEY_MINUS
    jne wait_key
    xor dx, dx
    mov ax, 0FFFFh
    jmp wheel_indicator
wheel_plus:
    mov dx, 0FFFFh
    xor ax, ax
wheel_indicator:
    push cs
    pop es
    mov di, MPC60_BITMAP_OFFSET+32*30+21
    mov cx, 6
.mark_wheel:
    mov [es:di], dx
    mov [es:di+12*30], ax
    add di, 30
    loop .mark_wheel
    call mpc60_graphics_present
    jmp wait_key
leave_graphics:
    call mpc60_graphics_end
    jmp exit_page
sleep:
    hlt
    jmp wait_key

exit_page:
    mpc60_clear_text
    mpc60_page_leave

mpc60_define_graphics
last_pad: db 0
