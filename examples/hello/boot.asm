; Stock Vimana 3.15B5 cold SYS entry. The host build pins the original ROM.
; The native initialized data is restored on the MPC60 from its own EPROM.
bits 16
cpu 186
org 0

%ifndef MPC60_RESERVE_BYTES
%define MPC60_RESERVE_BYTES 1536
%endif
%if MPC60_RESERVE_BYTES != 1536 && MPC60_RESERVE_BYTES != 3072
    %error "Unsupported cold-start page lease"
%endif
%define COLD_POOL_END (0FFFEh - MPC60_RESERVE_BYTES)
%define COLD_PAGE_SEG (08000h - MPC60_RESERVE_BYTES / 16)

%macro require 2
    cmp %1, %2
    jne incompatible
%endmacro

entry:
    cli
    cld
    mov ax, ss
    require ax, 0040h
    require sp, 45B4h
    mov ax, cs
    require ax, 0500h
    cmp bp, 0100h
    jb incompatible
    cmp bp, 26D4h
    ja incompatible

    mov ax, 144Dh
    mov es, ax
    require word [es:bp+2], 0218h
    require word [es:bp+4], 0C473h
    require word [es:bp+8], 144Dh
    lea bx, [bp+40h]
    require word [es:bp], bx
    require word [es:bx+2], 0142h
    require word [es:bx+4], 0C473h
    lea ax, [bp+29h]
    require word [es:bp+6], ax

    mov ax, 049Eh
    mov ds, ax
    require word [59A0h], 6380h
    require word [59A2h], 2000h
    require word [59A8h], 6380h
    require word [59AAh], 2000h
    require word [59ACh], 0FFFEh
    require word [59AEh], 7000h
    require byte [5D8Ah], 0FFh
    require byte [59B0h], 0FFh
    require byte [580Fh], 0
    require word [5D8Ch], 0
    require word [5D8Eh], 0
    require word [59B2h], 0
    require word [59B4h], 0
    mov ax, 2000h
    mov es, ax
    require byte [es:6380h], 0FFh

    ; Own the temporary top of the empty pool before writing the example.
    mov word [59ACh], COLD_POOL_END
    push cs
    pop ds
    mov ax, COLD_PAGE_SEG
    mov es, ax
    xor di, di
    mov si, page-entry
    mov cx, page_end-page
    rep movsb

    ; Run the restore tail outside [05000h,05000h + body length).
    push ss
    pop es
    sub sp, 80h
    mov di, sp
    mov si, restore_tail-entry
    mov cx, 80h
    rep movsb
    mov ax, sp
    push ss
    push ax
    retf

incompatible:
    jmp incompatible

restore_tail:
    mov ax, 0F811h
    mov ds, ax
    mov si, 0620h
    mov ax, 0500h
    mov es, ax
    xor di, di
    mov cx, body_end-entry
    rep movsb

    mov ax, 144Dh
    mov ss, ax
    lea sp, [bp-2]
    xor ax, ax
    mov es, ax
    ; Every intermediate NMI vector addresses a complete IRET.
    mov word [es:000Ah], 0495h
    mov word [es:0008h], 005Eh
    mov word [es:000Ah], 0E4D8h
    mov word [es:0048h], 0004h
    mov word [es:004Ah], 0E4D8h
    mov dx, 0FF56h
    mov ax, 0E001h
    out dx, ax
    mov dx, 0FF28h
    mov al, 80h
    out dx, al
    mov ax, 049Eh
    mov ds, ax
    sti
    jmp COLD_PAGE_SEG:0000h

    times 7Ah-($-restore_tail) db 90h
    iret
    nop
    iret
    times 80h-($-restore_tail) db 90h
page:
    incbin "page.bin"
page_end:
body_end:
%if body_end-entry > 1024
    %error "Cold body exceeds the 1024-byte restore contract"
%endif
%if page_end-page > MPC60_RESERVE_BYTES
    %error "Page does not fit its temporary SEQ reservation"
%endif
