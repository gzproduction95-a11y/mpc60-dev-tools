; Sound operations for one exclusive cold-start SND. See docs/api.md.

%ifndef MPC60_B5_AUDITION_INC
%define MPC60_B5_AUDITION_INC

; CS offsets for the Sound name and native DOS filename; failure label.

%macro mpc60_audition_load 3
    push cs
    push word %1
    call 0E30Eh:0AB5h             ; native descriptor lookup
    add sp, 4
    cmp ax, -4                    ; absent: never reuse or replace existing sample
    jne %3
    push word 0
    call 0E14Dh:001Eh
    add sp, 2
    push cs
    push word %2
    call 0E6D2h:0007h             ; native SND open, load and close
    add sp, 4
    test ax, ax
    jnz %3
    push cs
    push word %1
    call 0E30Eh:0AB5h
    add sp, 4
    cmp ax, 128
    jae %3
%endmacro

; CS offsets to Sound ID (word), owned voice slot (word), owner (byte); busy label.

%macro mpc60_audition_preview 4
    ; Only audition on an idle cold-boot DSP. The native preview binds
    ; a synthetic owner (61h/62h), not the Sound index passed as argument.
    xor bx, bx
%%check_idle:
    cmp byte [0AB4Fh+bx], 0FFh
    jne %4
    inc bx
    cmp bx, 16
    jb %%check_idle
    push word -1
    push word -1
    push word 33h
    push word [cs:%1]
    call 0E1FCh:0E35h              ; original Edit Sound audition wrapper
    add sp, 8
    xor bx, bx
%%find_voice:
    mov al, [0AB4Fh+bx]
    cmp al, 61h
    je %%bound
    cmp al, 62h
    je %%bound
    inc bx
    cmp bx, 16
    jb %%find_voice
    jmp %4
%%bound:
    mov [cs:%2], bx
    mov [cs:%3], al
%endmacro

; CS offset to the Sound ID word, after the owner has stopped preview.

%macro mpc60_audition_remove 1
    push word 1
    push word 0
    push word [cs:%1]
    call 0E30Eh:08D9h              ; remove this loaded sample and release allocation
    add sp, 6
%endmacro

; Emit outside the flow. BX is an unsigned DSP slot; AL receives its owner.
%macro mpc60_define_voice_owner_read 0
mpc60_voice_owner:
    cmp bx, 16
    jae %%invalid
    mov al, [0AB4Fh+bx]
    clc
    ret
%%invalid:
    xor al, al
    stc
    ret
%endmacro

; Emit the near stop routine outside the caller flow. Pass owned slot and owner offsets.

%macro mpc60_define_audition_stop 2
mpc60_audition_stop:
    pushf
    cli
    mov bx, [cs:%1]
    cmp bx, 16
    jae %%done
    mov word [cs:%1], -1
    mov al, [cs:%2]
    cmp [0AB4Fh+bx], al
    jne %%done
    push bx
    call 0E41Bh:0002h
    add sp, 2
%%done:
    popf
    ret
%endmacro

%endif
