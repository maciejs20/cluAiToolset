-- Fixture: Lua in the form the Object Manager generator produces for this source script:
--   local LAMP_ON_MS = 600000   -- 10 min
--   if tonumber(CLU221000001->lampMode) == 1 then
--     CLU221000001->lamp_kitchen->SwitchOn(LAMP_ON_MS)
--     Gate_HTTP->lastLamp = "kitchen"
--   end
-- lamp_kitchen is DOU1234 (DOUT, SwitchOn = method 1); lampMode and lastLamp are user features.


function switchLamp(force)
--ARG force=0
--BEGIN_INIT
	if force == nil then
		force = 0
	end
--END_INIT

	local LAMP_ON_MS = 600000   -- 10 min
	if tonumber(getVar("lampMode")) == 1 or force == 1 then
		DOU1234:execute(1, LAMP_ON_MS)
		CLU521000001:execute(0, "setVar(\"lastLamp\", \"kitchen\")")
		logInfo("switchLamp: ON")
	end

end
