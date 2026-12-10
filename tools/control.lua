-- A private single-owner mailbox. Only named controls reach emulated I/O.
local machine = manager.machine
local cpu = assert(machine.devices[":maincpu"])
local ram = assert(cpu.spaces.program)
local ports = machine.ioport.ports
local controls = {
    soft1 = {":Y1", "Soft Key 1"}, soft2 = {":Y1", "Soft Key 2"},
    soft3 = {":Y1", "Soft Key 3"}, soft4 = {":Y1", "Soft Key 4"},
    main = {":Y5", "Main Screen"}, play = {":Y7", "Play Start"},
    stop = {":Y7", "Stop"},
}
local pads = {
    bass = {":PB0", "Bass"}, tom4 = {":PB0", "Tom 4"},
    crash2 = {":PB0", "Crash 2"}, perc4 = {":PB0", "Perc 4"},
    snare2 = {":PB1", "Snare 2"}, tom3 = {":PB1", "Tom 3"},
    crash1 = {":PB1", "Crash 1"}, perc3 = {":PB1", "Perc 3"},
    snare1 = {":PB2", "Snare 1"}, tom2 = {":PB2", "Tom 2"},
    ride2 = {":PB2", "Ride 2"}, perc2 = {":PB2", "Perc 2"},
    hihat = {":PB3", "Hihat"}, tom1 = {":PB3", "Tom 1"},
    ride1 = {":PB3", "Ride 1"}, perc1 = {":PB3", "Perc 1"},
}
local dial = assert(ports[":DATAENTRY"])
local dial_field = assert(dial:field(0xff))

machine.debugger.visible_cpu = cpu
assert(cpu.debug:bpset(0xc0046, "w@28==d1 && w@2a==0",
                       'logerror "MPC60 TOOLS IVT0A_MAME_COMPAT" ; do w@2a=c000 ; g'))

local frame, next_request = 0, 1
local hold, wheel

local function lcd_row(row)
    local text = {}
    for col = 0, 39 do
        local value = ram:read_u8(0x4624 + row * 40 + col)
        text[#text+1] = value >= 32 and value <= 126 and string.char(value) or " "
    end
    return table.concat(text)
end

local function reply(outcome, data)
    local tmp = ("reply-%d.tmp"):format(next_request)
    local output = assert(io.open(tmp, "wb"))
    output:write(outcome, "\n", frame, "\n")
    for row = 0, 7 do output:write(lcd_row(row), "\n") end
    if data then output:write(data, "\n") end
    assert(output:close())
    assert(os.rename(tmp, ("reply-%d"):format(next_request)))
    next_request = next_request + 1
end

mpc60_control_subscription = emu.add_machine_frame_notifier(function()
    frame = frame + 1
    if hold then
        if frame >= hold.until_frame then
            hold.key:set_value(0)
            hold = nil
            reply("ok")
        end
        return
    end
    if wheel then
        if (dial:read() & 0xff) ~= wheel.value then
            wheel = nil
            reply("wheel-readback-failed")
        elseif wheel.remaining == 0 then
            wheel = nil
            reply("ok")
        else
            wheel.value = wheel.value + wheel.direction
            dial_field:set_value(wheel.value)
            wheel.remaining = wheel.remaining - 1
        end
        return
    end
    local file = io.open(("request-%d"):format(next_request), "rb")
    if not file then return end
    local request = file:read(64) or ""
    file:close()
    local key = request:match("^press ([a-z0-9]+)\n$")
    local pad = request:match("^pad ([a-z0-9]+)\n$")
    local location = controls[key] or pads[pad]
    local count = tonumber(request:match("^wheel (-?%d+)\n$"))
    local address, length = request:match("^read_ram (%d+) (%d+)\n$")
    if address then
        address, length = tonumber(address), tonumber(length)
        if length < 1 or length > 256 or address > 0x80000 - length then
            reply("invalid-request")
        else
            local data = {}
            for offset = 0, length - 1 do
                data[#data + 1] = ("%02x"):format(ram:read_u8(address + offset))
            end
            reply("ok", table.concat(data))
        end
    elseif request == "observe\n" then
        reply("ok")
    elseif request == "snapshot\n" then
        local ok = pcall(function() machine.video:snapshot() end)
        reply(ok and "ok" or "snapshot-failed")
    elseif request == "exit\n" then
        reply("ok")
        machine:exit()
    elseif location then
        local field = assert(ports[location[1]].fields[location[2]])
        field:set_value(1)
        hold = {key=field, until_frame=frame+6}
    elseif count and count ~= 0 and math.abs(count) <= 16 then
        local before = dial:read() & 0xff
        if before + count < 0 or before + count > 255 then
            reply("wheel-boundary")
        else
            wheel = {remaining=math.abs(count), value=before, direction=count>0 and 1 or -1}
        end
    else
        reply("invalid-request")
    end
end)
cpu.debug:go()
