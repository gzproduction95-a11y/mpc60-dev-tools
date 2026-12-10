; Queue one timing clock through the native stock B5 MIDI output ring.
%ifndef MPC60_B5_MIDI_INC
%define MPC60_B5_MIDI_INC

%macro mpc60_define_midi_clock 0
; BX=1..4 for MIDI Out 1..4. CF=0 means queued, CF=1 means rejected.
mpc60_midi_clock_pulse:
    pushf
    pusha
    cli
    cmp bx, 1
    jb %%rejected
    cmp bx, 4
    ja %%rejected
    cmp byte [6894h], 0
    jne %%rejected
    mov si, bx
    dec si
    shl si, 4
    add si, 017Ch
    cmp word [si], 8
    jne %%rejected
    cmp word [si+2], 8
    jae %%rejected
    mov cl, 0F8h
    call 0E9B0h:0094h
    popa
    popf
    clc
    ret
%%rejected:
    popa
    popf
    stc
    ret
%endmacro

%endif
