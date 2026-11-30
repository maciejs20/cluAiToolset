-- Example PC test of generated Lua with tools/harness/stubs.lua (fixture tests/fixtures/generated/switchLamp.lua).
-- Run from the repository root: lua5.3 tests/lua/test_harness_example.lua
package.path = "tools/harness/?.lua;" .. package.path
local H = require("stubs")

H.object("DOU1234", { [0] = 0 })
H.remote("CLU521000001")
dofile("tests/fixtures/generated/switchLamp.lua")

-- mode 1: lamp on for 10 min, remote feature write, one log line
H.reset()
H.vars.lampMode = 1
switchLamp()
H.check("mode 1 switches on", H.calls[1] == "DOU1234:execute(1,600000)", H.calls[1])
H.check("mode 1 writes remote feature", H.calls[2] == 'CLU521000001<<setVar("lastLamp", "kitchen")', H.calls[2])
H.check("mode 1 logs", H.logs[1] == "INFO switchLamp: ON", H.logs[1])

-- mode 0 without force: nothing
H.reset()
H.vars.lampMode = 0
switchLamp()
H.check("mode 0 does nothing", #H.calls == 0 and #H.logs == 0, #H.calls)

-- feature missing (nil) and force=1: on
H.reset()
switchLamp(1)
H.check("force switches on", H.calls[1] == "DOU1234:execute(1,600000)", H.calls[1])

H.finish()
