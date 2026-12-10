-- MAME 0.289: observe the stock cold handoff and drive the simulated panel.
local machine = manager.machine
local cpu = assert(machine.devices[":maincpu"])
local ram = assert(cpu.spaces.program)
machine.debugger.visible_cpu = cpu
local length = assert(tonumber(os.getenv("HELLO_BODY_BYTES")))
local native_play = os.getenv("HELLO_NATIVE_PLAY") == "1"
local no_input = os.getenv("HELLO_NO_INPUT") == "1"
local audition = os.getenv("HELLO_AUDITION") == "1"
local graphics = os.getenv("HELLO_GRAPHICS") == "1"
local guard_probe = os.getenv("HELLO_GUARD_PROBE") == "1"
local resident = os.getenv("HELLO_RESIDENT") == "1"
local program_notes = os.getenv("HELLO_STATE") == "notes"
local state = os.getenv("HELLO_STATE") == "1"
local disk = os.getenv("HELLO_DISK") == "1"
local disk_error = os.getenv("HELLO_DISK_ERROR") == "1"
local midi = os.getenv("HELLO_MIDI") == "1"
local midi_clocks = {}
if midi then
    local iobus = assert(cpu.spaces.io)
    for _, port in ipairs({0x100, 0x110, 0x120, 0x130}) do
        midi_clocks[port] = 0
        _G["mpc60_clock_tap_" .. port] = iobus:install_write_tap(port, port + 1,
            "mpc60_clock_witness_" .. port, function(offset, data, mask)
                if offset == port and (mask & 0xff) ~= 0 and (data & 0xff) == 0xf8 then
                    midi_clocks[port] = midi_clocks[port] + 1
                end
            end)
    end
end
local limit = tonumber(os.getenv("HELLO_LIMIT")) or 70

local function breakpoint(address, action, condition)
    local id = assert(cpu.debug:bpset(address, condition or "", action .. " ; g"))
    assert(cpu.debug:bplist()[id].address == address)
end

-- Existing stock-B5 MAME-only compatibility setup, before the SYS loader.
breakpoint(0xc0046, 'logerror "HELLO IVT0A_MAME_COMPAT" ; do w@2a=c000',
           "w@28==d1 && w@2a==0")
breakpoint(0xc4943, ('save "cold-before.bin",5000,%x'):format(length))
local entry_action = ('save "sys-entry.bin",5000,%x'):format(length)
if guard_probe then
    entry_action = entry_action .. ' ; save "pool-before-guard.bin",7fa00,600 ; do w@a38c=f5fe'
end
breakpoint(0x05000, entry_action)
local page_address = graphics and 0x7f400 or 0x7fa00
local observe_stack = os.getenv("HELLO_OBSERVE_STACK") == "1"
local foreground_ss = 0x144d
local stack_trace = { started = false, closed = false, reported = false }
local function stack_continuation_seen()
    local marker = io.open("stack-continuation.bin", "rb")
    if not marker then return false end
    marker:close()
    return true
end
if observe_stack then
    local begin_address = foreground_ss << 4
    _G.mpc60_foreground_stack_tap = ram:install_write_tap(
        begin_address, 0x16be7, "mpc60_foreground_stack", function(offset, _, mask)
            if stack_trace.closed or cpu.state.SS.value ~= foreground_ss then return end
            if not stack_trace.started then
                if cpu.state.CS.value ~= (page_address >> 4) then return end
                stack_trace.started = true
            end
            local sp = cpu.state.SP.value
            local address = offset + ((mask & 0x00ff) == 0 and 1 or 0)
            if stack_trace.minsp and sp >= stack_trace.minsp and address >= stack_trace.lowest then return end
            if stack_continuation_seen() then
                stack_trace.closed = true
                return
            end
            stack_trace.minsp = math.min(stack_trace.minsp or sp, sp)
            stack_trace.lowest = math.min(stack_trace.lowest or address, address)
        end)
end
local page_action = ('logerror "HELLO PAGE sp=%%04X" ,sp ; save "cold-restored.bin",5000,%x'):format(length)
local continuation = 'logerror "HELLO NATIVE_CONTINUATION end=%04X",w@a38c'
if observe_stack then
    continuation = continuation .. ' ; save "stack-continuation.bin",0,1'
end
if graphics then
    page_action = page_action .. ' ; save "lcd-owner-before.bin",10eae,4'
    continuation = continuation .. ' ; save "lcd-owner-after.bin",10eae,4'
end
if resident then
    page_action = page_action .. ' ; save "resident-before.bin",7fa00,80'
end
if program_notes then
    page_action = page_action .. ' ; save "program-before.bin",1cbe0,3bf4'
    continuation = continuation .. ' ; save "program-after.bin",1cbe0,3bf4'
end
breakpoint(page_address, page_action)
if audition then
    continuation = continuation .. ' ; save "sound-after.bin",f583,1200 ; save "voices-after.bin",f52f,10'
end
breakpoint(0xc4948, continuation)
breakpoint(0xc4ab7, 'logerror "HELLO NATIVE_ALL_RETURN"')

local ports = machine.ioport.ports
local soft1 = assert(ports[":Y1"].fields["Soft Key 1"])
local soft4 = assert(ports[":Y1"].fields["Soft Key 4"])
local main = assert(ports[":Y5"].fields["Main Screen"])
local play = assert(ports[":Y7"].fields["Play Start"])
local stop = assert(ports[":Y7"].fields.Stop)
local soft2 = assert(ports[":Y1"].fields["Soft Key 2"])
local held, release_at
local phase = "hello"
local cancelled_scsi = false
local graphics_wheel_offset
local stable_guard_frames = 0
local last_ready, seen_normalize
local ready_clock
local function idle_clock()
    -- B5 native 100 Hz clock (049E:A8EF), also used by the old exit timer.
    return ram:read_u16(0xf2cf)
end
local min_tick, stop_tick, stable_at
local stop_reported, stopped_sent, voice_released = false, nil, false
local lows, highs = {}, {}
local peak, audio_frames, stopped_at = 0, 0, nil
local function reset_window()
    lows, highs, peak, audio_frames = {}, {}, 0, 0
end

if audition then
    assert(machine.sounds[":dsp"]).hook = true
    emu.register_sound_update(function(data)
        if phase ~= "soft1" and phase ~= "audio_stop" then return end
        local channels = data[":dsp"]
        if not channels then return end
        for index, samples in ipairs(channels) do
            local lo, hi = lows[index] or 1, highs[index] or -1
            for _, sample in ipairs(samples) do
                lo, hi = math.min(lo, sample), math.max(hi, sample)
                audio_frames = audio_frames + 1
            end
            lows[index], highs[index] = lo, hi
            peak = math.max(peak, hi - lo)
        end
    end)
end

local function demo_slot()
    for slot = 0, 127 do
        local name = {}
        for index = 0, 7 do
            name[#name+1] = string.char(ram:read_u8(0xf583+slot*36+index))
        end
        if table.concat(name) == "TOOLDEMO" then return slot end
    end
end

local function demo_voices()
    local count = 0
    for voice = 0, 15 do
        local owner = ram:read_u8(0xf52f + voice)
        if owner == 0x61 or owner == 0x62 then count = count + 1 end
    end
    return count
end

local function row(n)
    local chars = {}
    for col = 0, 39 do
        local byte = ram:read_u8(0x4624 + n * 40 + col)
        chars[#chars + 1] = byte >= 32 and byte <= 126 and string.char(byte) or " "
    end
    return table.concat(chars)
end

local function press(key, seconds)
    key:set_value(1)
    held, release_at = key, seconds + 0.125
end

local function verified_graphics_frame(pad_mark, wheel_offset)
    if not graphics or ram:read_u8(0xb50c) ~= 1 then return false end
    if ram:read_u16(0x10eae) ~= 0x400 or ram:read_u16(0x10eb0) ~= 0x7f40 then return false end
    if ram:read_u16(0xa38c) ~= 0xf3fe then return false end
    local vram = assert(machine.devices[":lcdc"].spaces.videoram)
    for y = 0, 63 do
        for x = 0, 29 do
            local block = y >= 18 and y < 24 and (x == 3 or x == 4 or x == 21 or x == 22)
            local left_mark = pad_mark and y >= 32 and y < 38 and (x == 3 or x == 4)
            local right_mark = wheel_offset and y >= wheel_offset and y < wheel_offset + 6 and
                               (x == 21 or x == 22)
            local expected = (y == 2 or y == 61 or block or left_mark or right_mark) and 255 or 0
            local offset = y * 30 + x
            if vram:read_u8(offset) ~= expected or ram:read_u8(0x7f800 + offset) ~= expected then
                return false
            end
        end
    end
    return true
end

local function resident_intact()
    local signature = "M60RESIDENT V1"
    if ram:read_u16(0xa38c) ~= 0xf9fe or ram:read_u16(0xa38e) ~= 0x7000 then
        return false
    end
    for index = 1, #signature do
        if ram:read_u8(0x7fc00 + index - 1) ~= signature:byte(index) then return false end
    end
    return true
end

local function seq_tick()
    return ram:read_u16(0xa790) | (ram:read_u16(0xa792) << 16)
end

hello_observer = emu.add_machine_frame_notifier(function()
    local seconds = machine.time:as_double()
    if observe_stack and stack_trace.minsp and not stack_trace.reported and stack_continuation_seen() then
        stack_trace.closed = true
        stack_trace.reported = true
        print(("HELLO FOREGROUND_STACK_OBSERVED ss=%04X minsp=%04X lowest=%05X"):
              format(foreground_ss, stack_trace.minsp, stack_trace.lowest))
    end
    if held and seconds >= release_at then
        held:set_value(0)
        held = nil
    end
    local home = row(0):find("Play/Record", 1, true) and row(3):find("Track Data", 1, true)
    local title = "HELLO MPC60"
    if audition then title = "MPC60 TOOLS AUDITION" end
    if resident then title = "MPC60 RESIDENT" end
    if midi then title = "MPC60 MIDI CLOCK" end
    local ready = audition and "TEST SAMPLE READY" or "WAITING FOR SOFT 1"
    if audition and row(7):find("Normalizing volume", 1, true) and not seen_normalize then
        seen_normalize = true
        print(("HELLO NORMALIZE %.3f"):format(seconds))
    end
    if guard_probe and cpu.state.CS.value == 0x500 and ram:read_u16(0xa38c) == 0xf5fe then
        local pc = 0x5000 + cpu.state.IP.value
        if ram:read_u8(pc) == 0xeb and ram:read_u8(pc + 1) == 0xfe then
            stable_guard_frames = stable_guard_frames + 1
            if stable_guard_frames == 3 then
                local out = assert(io.open("pool-after-guard.bin", "wb"))
                for offset = 0, 1535 do out:write(string.char(ram:read_u8(0x7fa00 + offset))) end
                assert(out:close())
                print("HELLO SYNTHETIC_GUARD_REJECTED")
                machine:exit()
            end
        end
    elseif phase == "hello" and verified_graphics_frame() then
        print("HELLO GRAPHICS_VRAM_AND_CANVAS_MATCH")
        machine.video:snapshot()
        press(assert(ports[":PB0"].fields["Perc 4"]), seconds)
        phase = "graphics_pad"
    elseif phase == "graphics_pad" and not held and verified_graphics_frame(true) then
        print("HELLO GRAPHICS_PAD_RENDERED")
        assert(ports[":DATAENTRY"]:field(0xff)):set_value(1)
        phase = "graphics_wheel_first"
    elseif phase == "graphics_wheel_first" and
           (verified_graphics_frame(true, 32) or verified_graphics_frame(true, 44)) then
        graphics_wheel_offset = verified_graphics_frame(true, 32) and 44 or 32
        print("HELLO GRAPHICS_WHEEL_FIRST")
        assert(ports[":DATAENTRY"]:field(0xff)):set_value(0)
        phase = "graphics_wheel_second"
    elseif phase == "graphics_wheel_second" and verified_graphics_frame(true, graphics_wheel_offset) then
        print("HELLO GRAPHICS_WHEEL_BOTH_DIRECTIONS")
        machine.video:snapshot()
        press(main, seconds)
        phase = "main"
    elseif phase == "hello" and state and row(0):find("MPC60 STATE INSPECTOR", 1, true) and
           row(2):find("PROGRAM SLOTS AND BOUNDS OK", 1, true) then
        print("HELLO PROGRAM_BOUNDED_LOOKUP")
        press(main, seconds)
        phase = "main"
    elseif phase == "hello" and program_notes and row(0):find("MPC60 PROGRAM NOTES", 1, true) and
           row(2):find("PROGRAM NOTE BOUNDS OK", 1, true) then
        print("HELLO PROGRAM_NOTE_BOUNDED_LOOKUP")
        if row(4):find("PROGRAM PAD BOUNDS OK", 1, true) then
            print("HELLO PROGRAM_PAD_BOUNDED_LOOKUP")
        end
        press(main, seconds)
        phase = "main"
    elseif phase == "hello" and disk and row(0):find("MPC60 DISK READER", 1, true) and
           row(2):find(disk_error and "DISK DATA UNAVAILABLE" or "DISK READ AND SHORT READ OK", 1, true) then
        print("HELLO DISK_RESULT")
        press(main, seconds)
        phase = "main"
    elseif phase == "idle_ready" then
        if not row(0):find(title, 1, true) or not row(2):find(ready, 1, true) then
            print(("HELLO IDLE_LOST_ELAPSED %.3f"):format(seconds - last_ready))
            print(("HELLO IDLE_LOST_TICKS %d"):format((idle_clock() - ready_clock) & 0xffff))
            phase = "idle_lost"
        elseif ((idle_clock() - ready_clock) & 0xffff) >= 3300 then
            assert(demo_slot() ~= nil, "test sample lost while waiting")
            assert(demo_voices() == 0, "unsolicited test voice while waiting")
            assert(not row(7):find("Normalizing volume", 1, true), "stale native loading status")
            print(("HELLO READY_AFTER_IDLE %.3f"):format(seconds - last_ready))
            press(soft1, seconds)
            phase = "soft1"
        end
    elseif phase == "idle_lost" and (home or row(0):find("System information", 1, true)) then
        print("HELLO LEFT_WITHOUT_INPUT")
        machine:exit()
    elseif phase == "hello" and row(0):find(title, 1, true) and row(2):find(ready, 1, true) then
        assert(ram:read_u16(0xa38c) == 0xf9fe, "temporary sequence limit")
        print("HELLO LCD_VISIBLE")
        if audition then
            last_ready, ready_clock = seconds, idle_clock()
            print(("HELLO READY_CLOCK %d"):format(ready_clock))
            phase = "idle_ready"
        elseif no_input then
            phase = "main"
        else
            press(soft1, seconds)
            phase = "soft1"
        end
    elseif audition and phase == "soft1" and not held and peak > 0.005 and demo_voices() == 1 and
           row(2):find("PREVIEW REQUESTED", 1, true) then
        print(("HELLO AUDITION_AUDIO peak=%.6f samples=%d slot=%s voices=%d"):format(peak, audio_frames, tostring(demo_slot()), demo_voices()))
        print("HELLO SOFT1_RESPONSE")
        press(soft2, seconds)
        stopped_sent = seconds
        phase = "audio_stop"
    elseif phase == "audio_stop" and row(2):find("PREVIEW STOPPED", 1, true) then
        if not stopped_at then
            reset_window()
            stopped_at = seconds + 0.15
        elseif seconds < stopped_at then
            reset_window()
        elseif seconds >= stopped_at + 0.22 and not held and not stop_reported then
            stop_reported = true
            print(("HELLO AUDIO_STOP_WINDOW peak=%.6f samples=%d voices=%d"):format(
                peak, audio_frames, demo_voices()))
        end
        if not voice_released and demo_voices() == 0 and seconds - stopped_sent < 0.30 then
            voice_released = true
            print("HELLO AUDITION_VOICE_RELEASED")
        end
        if stop_reported and voice_released and peak <= 0.002 and audio_frames > 0 and demo_voices() == 0 then
            print(("HELLO AUDITION_SILENT peak=%.6f samples=%d"):format(peak, audio_frames))
            press(main, seconds)
            phase = "main"
        end
    elseif midi and phase == "soft1" and not held and row(2):find("CLOCK QUEUED", 1, true) then
        if midi_clocks[0x100] == 1 and midi_clocks[0x110] == 1 and
           midi_clocks[0x120] == 1 and midi_clocks[0x130] == 1 then
            print("HELLO MIDI_CLOCK_ALL_UARTS")
            print("HELLO SOFT1_RESPONSE")
            press(main, seconds)
            phase = "main"
        end
    elseif phase == "soft1" and not held and row(2):find("SOFT 1 RECEIVED", 1, true) then
        print("HELLO SOFT1_RESPONSE")
        press(main, seconds)
        phase = "main"
    elseif phase == "main" and no_input and not held and
           row(0):find("System information", 1, true) then
        -- The original startup can wait on its own information page.
        -- No key was injected in this test.
        print(("HELLO NATIVE_STARTUP_NO_INPUT %.3f"):format(seconds))
        print("HELLO DONE")
        machine:exit()
    elseif phase == "main" and (audition or graphics or resident or state or program_notes or disk or midi) and not held and not cancelled_scsi and
           row(7):find("Searching SCSI", 1, true) and row(7):find("<Cancel>", 1, true) then
        cancelled_scsi = true
        print("HELLO NATIVE_SCSI_CANCEL")
        press(soft4, seconds)
    elseif phase == "main" and not held and home then
        print("HELLO MAIN_VISIBLE")
        if resident then
            assert(resident_intact(), "resident lease or signature lost at Main")
            print("HELLO RESIDENT_MAIN")
        end
        if graphics then
            assert(ram:read_u8(0xb50c) == 0, "native text mode was not restored")
            print("HELLO GRAPHICS_RETURNED_TO_TEXT")
        end
        if audition and demo_slot() == nil then print("HELLO AUDITION_SAMPLE_REMOVED") end
        if native_play then
            press(play, seconds)
            phase = "play"
        else
            print("HELLO DONE")
            machine:exit()
        end
    elseif phase == "play" and ram:read_u8(0xf430) == 6 and ram:read_u8(0xc3df) == 6 then
        local tick = seq_tick()
        min_tick = min_tick or tick
        if not held and tick > min_tick + 4 then
            print(("HELLO PLAY_ADVANCED %d %d"):format(min_tick, tick))
            press(stop, seconds)
            phase = "stop"
        end
    elseif phase == "stop" and not held and home and ram:read_u8(0xf430) == 0 and
           ram:read_u8(0xc3df) == 0 and ram:read_u16(0xc3e0) == 0 then
        local tick = seq_tick()
        if stop_tick ~= tick then
            stop_tick, stable_at = tick, seconds
        elseif seconds - stable_at >= 0.3 then
            print(("HELLO STOP_HELD %d"):format(tick))
            if resident then
                assert(resident_intact(), "resident lease or signature lost after play/stop")
                local output = assert(io.open("resident-after.bin", "wb"))
                for offset = 0, 127 do output:write(string.char(ram:read_u8(0x7fa00 + offset))) end
                assert(output:close())
                print("HELLO RESIDENT_AFTER_STOP")
            end
            print("HELLO DONE")
            machine:exit()
        end
    end
    if seconds >= limit then
        print(("HELLO TIMEOUT phase=%s cs=%04x ip=%04x lcd=%s / %s"):format(
            phase, cpu.state.CS.value, cpu.state.IP.value, row(0), row(2)))
        print("HELLO LAST_ROW " .. row(7))
        machine:exit()
    end
end)
cpu.debug:go()
