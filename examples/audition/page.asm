; Experimental cold-boot audition on exact Vimana 3.15B5.
bits 16
cpu 186
org 0
%include "b5_ui.inc"
%include "b5_audition.inc"

entry:
    mpc60_page_enter
    call draw_page
%ifdef MPC60_AUDITION_CHECK_VOICE_OWNER
    mov bx, 16
    call mpc60_voice_owner
    jnc voice_query_failed
%endif
    mov si, loading-entry
    call message
    mpc60_audition_load sound_name-entry, filename-entry, unavailable
    mov [cs:sound_id-entry], ax
    mov si, ready-entry
    jmp start_loop
unavailable:
    mov si, failed-entry
start_loop:
    ; The native loader owns row 7 until it returns. Redraw the whole page.
    push si
    call draw_page
    pop si
    call message
wait_key:
    mpc60_read_key sleep
    cmp al, MPC60_KEY_MAIN
    je exit_page
    cmp word [cs:sound_id-entry], -1
    je wait_key
    cmp al, MPC60_KEY_SOFT1
    je preview
    cmp al, MPC60_KEY_SOFT2
    jne wait_key
    call mpc60_audition_stop
    mov si, stopped-entry
    call message
    jmp wait_key
sleep:
    hlt
    jmp wait_key

preview:
    call mpc60_audition_stop
    mpc60_audition_preview sound_id-entry, voice_slot-entry, voice_owner-entry, wait_key
%ifdef MPC60_AUDITION_CHECK_VOICE_OWNER
    call mpc60_voice_owner
    jc voice_query_failed
    cmp al, [cs:voice_owner-entry]
    jne voice_query_failed
%endif
    mov si, requested-entry
    call message
    jmp wait_key

%ifdef MPC60_AUDITION_CHECK_VOICE_OWNER
voice_query_failed:
    mov si, voice_error-entry
    call message
    jmp wait_key
%endif

exit_page:
    cmp word [cs:sound_id-entry], -1
    je finish
    call mpc60_audition_stop
    mpc60_audition_remove sound_id-entry
finish:
    mpc60_clear_text
    mpc60_page_leave

mpc60_define_audition_stop voice_slot-entry, voice_owner-entry
%ifdef MPC60_AUDITION_CHECK_VOICE_OWNER
mpc60_define_voice_owner_read
%endif

draw_page:
    mpc60_clear_text
    xor bx, bx
    mov si, title-entry
    call mpc60_text_line
    mov bx, 0100h
    mov si, directions-entry
    jmp mpc60_text_line

message:
    mov bx, 0200h
    jmp mpc60_text_line
mpc60_define_text_line

title:      db "MPC60 TOOLS AUDITION", 0
%ifdef MPC60_AUDITION_CHECK_VOICE_OWNER
directions: db "1 PLAY  2 STOP  MAIN EXIT", 0
loading:    db "LOADING", 0
%else
directions: db "SOFT 1 PLAY  SOFT 2 STOP  MAIN EXIT", 0
loading:    db "LOADING TEST SAMPLE", 0
%endif
ready:      db "TEST SAMPLE READY   ", 0
failed:     db "SND UNAVAILABLE     ", 0
requested:  db "PREVIEW REQUESTED   ", 0
stopped:    db "PREVIEW STOPPED     ", 0
sound_name: db "TOOLDEMO", 0
filename:   db "TOOLDEMO        SND", 0
sound_id:   dw -1
voice_slot: dw -1
voice_owner: db 0
%ifdef MPC60_AUDITION_CHECK_VOICE_OWNER
voice_error: db "VOICE QUERY FAILED", 0
%endif
