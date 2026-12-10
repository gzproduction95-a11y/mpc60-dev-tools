; Checked read-only queries for the original B5 foreground context.
%ifndef MPC60_B5_STATE_INC
%define MPC60_B5_STATE_INC

; DX:AX is a coherent 32-bit native Sequence clock.
%macro mpc60_read_sequence_clock 0
    pushf
    cli
    mov ax, [5DB0h]
    mov dx, [5DB2h]
    popf
%endmacro

%macro mpc60_define_program_lookup 0
; AX = unsigned slot 0..7. CF=0 gives canonical DX:AX Program address.
; CF=1 returns 0000:0000. No Program is selected or pinned by this query.
mpc60_program_slot:
    push bx
    push cx
    push si
    push es
    cmp ax, 7
    ja %%invalid
    mov si, ax
    mov bx, 177Ah
    mov es, bx
    cmp word [es:5440h], 077Eh
    jne %%invalid
    cmp word [es:5442h], 8
    jne %%invalid
    push ax
    call 0E839h:0021h
    add sp, 2
    cmp dx, 177Ah
    jne %%invalid
    imul si, 077Eh
    add si, 5444h
    cmp ax, si
    jne %%invalid
    clc
    jmp %%done
%%invalid:
    xor ax, ax
    xor dx, dx
    stc
%%done:
    pop es
    pop si
    pop cx
    pop bx
    ret
%endmacro

%macro mpc60_define_program_note_lookup 0
; AX = Program slot, BX = MIDI Note 35..98.
; On success DX:AX points to one 24-byte read-only Note record.
mpc60_program_note:
    push bx
    cmp bx, 35
    jb %%invalid
    cmp bx, 98
    ja %%invalid
    call mpc60_program_slot
    jc %%done
    sub bx, 35
    imul bx, 18h
    add ax, 003Eh
    add ax, bx
    clc
    jmp %%done
%%invalid:
    xor ax, ax
    xor dx, dx
    stc
%%done:
    pop bx
    ret
%endmacro

%macro mpc60_define_program_pad_lookup 0
; AX = Program slot, BX = native bank-inclusive Pad index 0..63.
; CF=0 returns the stored 34..98 mapping in AX. CF=1 returns AX=0.
mpc60_program_pad_note:
    push dx
    push si
    push es
    cmp bx, 63
    ja %%invalid
    call mpc60_program_slot
    jc %%invalid
    mov es, dx
    mov si, ax
    mov al, [es:bx+si+073Eh]
    cmp al, 34
    jb %%invalid
    cmp al, 98
    ja %%invalid
    xor ah, ah
    clc
    jmp %%done
%%invalid:
    xor ax, ax
    stc
%%done:
    pop es
    pop si
    pop dx
    ret
%endmacro

%endif
