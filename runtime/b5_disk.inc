; Exclusive foreground disk read of the optional Tools configuration file.
%ifndef MPC60_B5_DISK_INC
%define MPC60_B5_DISK_INC

MPC60_DISK_BUFFER equ 0400h
MPC60_DISK_LIMIT  equ 256

%ifndef MPC60_NATIVE_DATA_NAME
%define MPC60_NATIVE_DATA_NAME "TOOLDATA        BIN"
%endif

%macro mpc60_define_disk_read 0
; CX = exact bytes from TOOLDATA.BIN; destination CS:0400.
; On short read or another error, CF=1 and buffer content is unspecified.
mpc60_disk_read:
    pushf
    pusha
    push es
    push bp
    mov bp, sp
    sub sp, 6
    mov [bp-2], cx
    mov ax, cs
    cmp ax, 7FA0h
    jne %%failure
    cmp word [59ACh], 0F9FEh
    jne %%failure
    jcxz %%failure
    cmp cx, MPC60_DISK_LIMIT
    ja %%failure

    push word 0
    call 0E14Dh:001Eh
    add sp, 2
    push cs
    push word %%filename-$$
    call 0E126h:0051h
    add sp, 4
    cmp ax, 1
    jb %%failure
    cmp ax, 4
    ja %%failure

    mov [bp-4], ax
    push word [bp-2]
    push ax
    push cs
    push word MPC60_DISK_BUFFER
    call 0E14Dh:009Bh
    add sp, 8
    mov [bp-6], ax
    push word [bp-4]
    call 0E126h:0093h
    add sp, 2
    test ax, ax
    jne %%failure
    cmp word [bp-6], 0
    jne %%failure

    mov sp, bp
    pop bp
    pop es
    popa
    popf
    clc
    ret
%%failure:
    mov sp, bp
    pop bp
    pop es
    popa
    popf
    stc
    ret

%%filename: db MPC60_NATIVE_DATA_NAME, 0
%endmacro

%endif
