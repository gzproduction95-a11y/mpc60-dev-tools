; Exclusive stock B5 cold foreground graphics.
; Requires --reserve-bytes 3072; the caller must finish before leaving the page.
%ifndef MPC60_B5_GRAPHICS_INC
%define MPC60_B5_GRAPHICS_INC

MPC60_BITMAP_OFFSET equ 0400h
MPC60_BITMAP_SIZE   equ 1920

%macro mpc60_define_graphics 0
%if MPC60_RESERVE_BYTES != 3072
    %error "Graphics requires --reserve-bytes 3072"
%endif
mpc60_graphics_begin:
    pushf
    pusha
    push es
    mov ax, cs
    cmp ax, 7F40h
    jne %%reject
    cmp word [59ACh], 0F3FEh
    jne %%reject
    cmp byte [6B2Ch], 0
    jne %%reject
    cmp byte [cs:%%active-$$], 0
    jne %%reject

    mov ax, [0C4CEh]
    mov [cs:%%prior_offset-$$], ax
    mov ax, [0C4D0h]
    mov [cs:%%prior_segment-$$], ax
    push cs
    pop es
    mov di, MPC60_BITMAP_OFFSET
    mov cx, MPC60_BITMAP_SIZE / 2
    xor ax, ax
    cld
    rep stosw
    mov word [0C4CEh], MPC60_BITMAP_OFFSET
    mov [0C4D0h], cs
    push ds
    call 0D917h:0FB1h
    pop ds
    mov byte [cs:%%active-$$], 1
    jmp %%success

mpc60_graphics_present:
    pushf
    pusha
    push es
    cmp byte [cs:%%active-$$], 1
    jne %%reject
    push ds
    call 0D917h:0F5Ah
    pop ds
    jmp %%success

mpc60_graphics_end:
    pushf
    pusha
    push es
    cmp byte [cs:%%active-$$], 1
    jne %%reject
    push ds
    call 0D917h:0405h
    pop ds
    mov ax, [cs:%%prior_offset-$$]
    mov [0C4CEh], ax
    mov ax, [cs:%%prior_segment-$$]
    mov [0C4D0h], ax
    mov byte [cs:%%active-$$], 0
%%success:
    pop es
    popa
    popf
    clc
    ret
%%reject:
    pop es
    popa
    popf
    stc
    ret

%%active:         db 0
%%prior_offset:   dw 0
%%prior_segment:  dw 0
%endmacro

%endif
