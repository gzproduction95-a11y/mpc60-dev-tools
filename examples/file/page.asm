; Read a small configuration block from the same stock cold-start disk.
bits 16
cpu 186
org 0
%include "b5_ui.inc"
%include "b5_disk.inc"

entry:
    mpc60_page_enter
    mpc60_clear_text
    xor bx, bx
    mov si, title-entry
    call mpc60_text_line
    mov bx, 5
.read_again:
    mov cx, config_end-config+1
    call mpc60_disk_read
    jnc failed

    mov cx, config_end-config
    call mpc60_disk_read
    jc failed
    push ds
    push cs
    pop ds
    push cs
    pop es
    mov si, config-entry
    mov di, MPC60_DISK_BUFFER
    mov cx, config_end-config
    cld
    repe cmpsb
    pop ds
    jnz failed
    dec bx
    jnz .read_again
    mov si, success-entry
    jmp display
failed:
    mov si, error-entry
display:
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
mpc60_define_disk_read

title:      db "MPC60 DISK READER", 0
success:    db "DISK READ AND SHORT READ OK", 0
error:      db "DISK DATA UNAVAILABLE", 0
config:     db "M60TOOLSD64"
config_end:
