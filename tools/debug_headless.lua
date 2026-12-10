-- Record two bounded debugger artifacts for the exact stock B5 runtime.
local machine = manager.machine
local cpu = assert(machine.devices[":maincpu"])
local debugger = machine.debugger
debugger.visible_cpu = cpu
debugger:command("dasm reset-disassembly.txt,ffff0,10")
assert(cpu.debug:bpset(0xc0046, "w@28==d1 && w@2a==0",
    'logerror "MPC60 TOOLS IVT0A_MAME_COMPAT" ; do w@2a=c000 ; g'))
assert(cpu.debug:bpset(0x05000, "",
    "dasm sys-entry-disassembly.txt,5000,10 ; quit"))
