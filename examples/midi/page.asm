; One MIDI Clock byte on each native output, triggered by Soft 1.
bits 16
cpu 186
org 0
%include "b5_ui.inc"
%include "b5_midi.inc"

entry:
    mpc60_page_enter
    mpc60_clear_text
    xor bx, bx
    mov si, title-entry
    call mpc60_text_line
    mov bx, 0200h
    mov si, ready-entry
    call mpc60_text_line
wait_key:
    mpc60_read_key sleep
    cmp al, MPC60_KEY_MAIN
    je exit_page
    cmp al, MPC60_KEY_SOFT1
    jne wait_key
    xor bx, bx
    call mpc60_midi_clock_pulse
    jnc rejected
    mov bx, 5
    call mpc60_midi_clock_pulse
    jnc rejected
    mov bx, 1
.send:
    call mpc60_midi_clock_pulse
    jc rejected
    inc bx
    cmp bx, 5
    jb .send
    mov si, sent-entry
    jmp display
rejected:
    mov si, failed-entry
display:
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
mpc60_define_midi_clock

title:  db "MPC60 MIDI CLOCK", 0
ready:  db "WAITING FOR SOFT 1", 0
sent:   db "SOFT 1 RECEIVED: CLOCK QUEUED", 0
failed: db "MIDI CLOCK REQUEST REJECTED ", 0
