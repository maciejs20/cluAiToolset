# Writing scripts

Rules and patterns for script sources. They apply to every controller; Gate specifics are in
[06-clu-vs-gate.md](06-clu-vs-gate.md). The generator rules (no `->` in comments, an OML assignment alone on its
line, names, reserved words) and the style rule of one OML command per line are in
[03-oml-generator.md](03-oml-generator.md) and are not repeated here.

## Scope of a change

- Fix the existing script. Do not add scripts, user features or registers when existing ones are enough. Keep names.
- Read the whole script and every event command and script that calls it (`system.xml`, `grep` over `scripts/`)
  before changing it.
- Do not touch unrelated scripts. Do not "clean up" code nobody asked about, do not implement features not specified or not related to user prompt. Do not assume - if unsure ask operator.
- New user features (NUMBER, STRING), new scripts, property values and event commands go into the package through
  the toolset ([02-project-package.md](02-project-package.md#supported-edits)), and so do renames and new timers.
  Only new hardware objects and other virtual objects are created by the operator in OM; give their name, type and
  controller.

## File layout

Every script file has this order:

1. Short header comment: name, purpose, how it is invoked (which event, timer or script), the user features it
   reads and writes, and the line `-- RAW-ALLOWED: op. YYYY-MM-DD <reason>` only when the operator ordered raw calls
   (see below). No change history and no list of past decisions in a script: they go only into
   `working/<project>/CHANGELOG.md` (op. 2026-12-04). Comments reach the controller: the generated files and the
   controller's `user.lua` in a diagnostic pack hold them (confirmed in snapshot), so they take space on the
   controller's volume; whether they cost RAM at run time is unconfirmed (Lua drops comments when it compiles). Keep comments to what the code needs; when a script is changed, remove its old history block.
2. Constants: `local NAME_UNIT = value -- reason`, aligned `=`, one per line. Every time, threshold, level and object
   name is a constant here; the body has no magic numbers or strings.
3. `local FN = "<script name>"`, `local LOG_LEVEL = 1` and the log helpers.
4. Local helper functions, each defined before use, each with a one-line contract comment.
5. The top-level body with early-return guards.

```lua
-- calcTempLiving
-- Purpose: living-room temperature for thermo_living: 75 % panel sensor + 25 % second sensor.
-- Invoked: onTimer5min (Timer timer_5min OnTimer).
-- Features: tempSecond (input), tempLiving (result).

local FN          = "calcTempLiving"   -- exact script name
local LOG_LEVEL   = 1                  -- 0 silent, 1 actions and errors, 2 diagnostics
local W_PANEL_PCT = 75                 -- weight of the panel sensor (operator decision 2026-11-30)
local W_OTHER_PCT = 25                 -- weight of the second sensor
local MIN_T_C     = 5                  -- lowest plausible reading
local MAX_T_C     = 35                 -- highest plausible reading

local function plog(msg)
  if LOG_LEVEL >= 1 then
    logInfo(FN .. ": " .. msg)
  end
end

-- isValidTemp(t): true for a number (not NaN) within MIN_T_C..MAX_T_C
local function isValidTemp(t)
  if t == nil then
    return false
  end
  if t ~= t then
    return false
  end
  if t < MIN_T_C then
    return false
  end
  return t <= MAX_T_C
end

local panel = tonumber(CLU221000001->panel_living_TEMP->Value)
local other = tonumber(CLU221000001->tempSecond)
if isValidTemp(panel) == false then
  plog("panel reading invalid: " .. tostring(panel))
  return
end
local result = panel
if isValidTemp(other) then
  result = (panel * W_PANEL_PCT + other * W_OTHER_PCT) / (W_PANEL_PCT + W_OTHER_PCT)
end
CLU221000001->tempLiving = result
plog("panel=" .. tostring(panel) .. " other=" .. tostring(other) .. " -> " .. tostring(result))
```

## Style rules

- Constants carry their unit: `_MS` milliseconds, `_S` seconds, `_PCT` percent, `_PWM` device value 0..255, `_C`
  degrees, `_V` volts. Never mix units in one name.
- Check `nil` and the result of `tonumber` in separate `if` blocks before comparing, calculating or concatenating.
  A failed sensor read leads to the safe state (no action, or the documented fallback).
- No anonymous functions; handlers and helpers are named (`function autoOffOnChange(sender, event_args)`).
- Short single-purpose functions (aim for 60 lines at most); one statement per line; no one-line `if`.
- No local alias of a Grenton object: OM refuses `local lamp = CLU221000001->lamp` (a bare object reference); read
  a feature (`CLU221000001->lamp->Value`) or call a method instead.
- Helper names never collide with technical names (`DIM0001`) or reserved words.
- Write OML, never the generated forms: `obj:get/set/execute/add_event(index)`, `setVar` and `getVar` in a script
  are forbidden (`oml_lint` error; design decision, op. 2026-11-30). Only on the operator's explicit order a script
  may use them; it then carries `-- RAW-ALLOWED: op. YYYY-MM-DD <reason>` in its header, every build checks its
  indexes against the project's module interfaces ([03-oml-generator.md](03-oml-generator.md#rules-for-script-sources),
  rule 12), and every such call on an object found at run time runs under `pcall`.
- State shared between scripts or kept between calls of one script lives in `_G` under a name with a leading
  underscore, written with `rawset(_G, "_name", v)` and read with `rawget`. It is runtime-only.
- White and black lists are keyed by technical name with the friendly name as a comment:
  `DOU0001 = true, -- garage_light`.
- Indentation 2 spaces, ASCII only, LF line ends, final newline.
- Code comments say why, not what. Any language in ASCII, consistently within a project; the toolset does not
  prescribe one (op. 2026-11-30).

## Logging

- Each script keeps its own local `plog`/`pdebug` helpers. A shared log script per controller with one-line
  wrappers was built and measured on the real generator output: about 1 % less generated code on a main CLU and none on a Gate, for a change of
  almost every script, so it is not used (design decision, op. 2026-12-04).
- `local FN = "<script name>"`; `plog(msg)` writes `logInfo(FN .. ": " .. msg)` when `LOG_LEVEL >= 1`; `pdebug`
  writes diagnostics when `LOG_LEVEL >= 2`. `LOG_LEVEL` is a constant in the file, not a user feature.
- Log what was done and every validation failure. Do not log idle cycles: a periodic summary only when something
  happened. For repeating error states log once per change of state (keep the last state code in `_G`).
- Format numbers with `tostring` (or `string.format`, confirmed on the main CLU and on a Gate HTTP); the log is text.
- The order of log lines does not prove the order of execution.
- Print the package version at start: `onInit` logs a line with the version and date of the package (for example
  `project <version> built <date>`; the log language is free) and stores it in `_G`, and a script that runs some time
  after the start (for example the first timer pass) logs it again (design decision, op. 2026-11-30): on one main CLU
  the `onInit` line was missing after a send while the later line arrived (confirmed on device, once).

## Built-in features first

Use what the controller offers instead of own registers (main CLU; a Gate has no `Hour` or `DayOfWeek`, see
[06-clu-vs-gate.md](06-clu-vs-gate.md)): `Hour` for day and night, `DayOfWeek` (0 Sunday, 6 Saturday) for weekends,
`LocalTime` for intervals, `Uptime` for time since start, Presence objects for "someone is there", Timer objects for
delays, Calendar objects for fixed times.

## Events before polling

React to events (input and presence events, HTTP requests, object value changes) instead of checking states in a
fast timer. A script started every few seconds runs thousands of times a day, competes with event handlers for the
controller's queue and makes problems likely (operator decision 2026-11-30). When a rule needs "after N seconds or
minutes", store the start time at the event (in a persistent user feature when it must survive a restart) and
evaluate it at the next event or in an existing slow periodic group (for example every 5 minutes). State the
resulting accuracy in the script header.

## Timers and periodic work

- Periodic work runs from Timer objects (`OnTimer`). Group work into a few timer scripts (`onTimer5min`,
  `onTimer10min`, `onTimer60min`) that call the worker scripts.
- After a start the first timer tick comes one full period later. A one-shot countdown timer started in `onInit`
  (for example 60 s) can run the periodic groups once early (`onDelayedStart`).
- Handlers must tolerate being called twice in a row (catch-up after a delay; unconfirmed, firmware dump) and being
  called with a stale state.

## Calling another controller

OM sends program text to the other controller, never values ([03-oml-generator.md](03-oml-generator.md#remote-calls)).
Rules that follow:

- Arguments and assigned values of a remote call may be literals or OML paths. Never a local variable, a script
  parameter or an expression with caller-side values: the other controller evaluates the text in its own globals,
  where they do not exist, and OM does not warn.
- To pass a run-time value, first copy it into a user feature of the calling controller, then use that feature as
  the argument or value. The toolset adds such features to the package (NUMBER or STRING; the names are free, for
  example one NUMBER and one STRING feature per controller that calls others). Do not change the feature until the
  call has completed: the receiver reads it back when it runs the call. On a Gate wrap the call in `clu.await(...)`
  when the order of operations matters (op. 2026-11-30); `clu.await` waits at most 800 ms, then the script ends
  without the rest of its work (Grenton knowledge base).
- Never build Lua text from external data (HTTP bodies, MQTT, user input) and send it to another controller.
- Treat a remote result as unreliable: check `tonumber(x)` and `nil`. `"error"` means a timeout: the receiver did not
  answer, also when the text did not compile there; a set or execute may still have run. In code that cannot yield a
  remote read returns `nil` after the request was sent (firmware dump 5.13, unconfirmed on device). Never use a
  remote read in code that cannot yield.
- String literals that go into a remote call must not contain a backslash or a line break.
- Send only changes. Every remote call is compiled on the receiver (firmware dump); a Gate that forwards many
  commands for every incoming message loads the main CLU (unconfirmed). Keep the last sent value per target in `_G` on
  the sender and plan a resend after the receiver restarts (detect it, for example, by the receiver's `Uptime` or by a
  user feature without persist that holds its default after a start).

```lua
-- on Gate_HTTP, started by the OnRequest event of the HTTP listener object "listener": hand a validated dimmer
-- level (0..1) from the request to the main CLU through the Gate feature paramNumber (NUMBER) and answer on every
-- path; clu.await because the answer must follow the change
local body = Gate_HTTP->listener->RequestBody
local level = nil
if type(body) == "table" then
  level = tonumber(body["level"])
end
if level == nil or level ~= level or level < 0 or level > 1 then
  Gate_HTTP->listener->StatusCode = 400
  Gate_HTTP->listener->ResponseBody = "level must be a number 0..1"
  Gate_HTTP->listener->SendResponse()
  return
end
Gate_HTTP->paramNumber = level
clu.await(CLU221000001->dim_hall->SetValue(Gate_HTTP->paramNumber))
Gate_HTTP->listener->StatusCode = 200
Gate_HTTP->listener->ResponseBody = "ok"
Gate_HTTP->listener->SendResponse()
```

## HTTP listener scripts (Gate)

Order: validate, execute, respond.

- Every path, also every validation failure, sets `StatusCode` and `ResponseBody` and calls `SendResponse()`.
  400 for bad data, 403 for a wrong key, 404 for an unknown target. Use only the codes the listener supports: 200,
  201, 202, 204, 205, 400, 403, 404, 405, 406, 408, 409, 410 (from OM code; 401 is not on the list).
- Do not call `Clear()` after `SendResponse()`: it erased the response body on a device test (confirmed on device).
- Check the request: `type(body) == "table"`, the key, every field with `tostring`/`tonumber`.
- Respond before slow remote work (temperature writes, remote reads) so the client does not time out, but after the
  work the client must be able to rely on. A `clu.await` that times out (800 ms) ends the script before it responds,
  and the HTTP client gets 500 Internal Server Error (Grenton knowledge base).
- `json.decode` on Gate only under `pcall`. With `ResponseType` JSON a request's `ResponseBody` may already be a
  table; check `StatusCode` and the type before use.

## Dynamic event handlers (add_event)

Dynamic event handlers can be used only with caution, if operator asks You to do so. Never use them by yourself, you need explicit approval as that is undocumented feature and may become unavailable in future firmware releases.

Static handlers configured in OM are the safe default. `add_event` from a script is a deliberate exception, for
example one handler on many lights. It needs raw generated forms (`add_event`, `get`, `execute` with indexes), so it
exists only on the operator's order in a RAW-ALLOWED script. It works (confirmed on device) under these rules:

- Register only after the object model exists: from a script called by `onInit`, never at load time.
- Register exactly once per runtime: guard with a `_G` flag (`if rawget(_G, "_autoOffRegistered") == true then
  return end` written as a full block) and set the flag after success. There is no way to remove a handler; a second
  registration adds a second handler (unconfirmed, firmware dump).
- `add_event` returns `nil` also on success: judge by `pcall`: `local ok = pcall(obj.add_event, obj, 0, handler)`.
- Pass a named global function. Never anything else as the handler argument.
- The `sender` argument is a light userdata: `sender == DIM0001` and `rawequal` are false although it is the same
  object, while `tostring(sender) == tostring(DIM0001)` (confirmed on device). Build the map
  `tostring(object) -> descriptor` in the current runtime; never store the strings; never call methods on `sender`.
- Never read the value from `event_args`; call `descriptor.object:get(0)` under `pcall`.
- Event index 0 is `OnValueChange` for DIMM, LEDRGB, LED_CHANNEL and DOUT (confirmed on device); check `system-gm.json`
  for any other class.
- Opt-in lists for relays (DOUT) and every critical class (fans, gates, pumps, power): never attach to all relays
  found in `_G`. Lights may be detected by name pattern with an exclusion list, but the name prefix does not give
  the class: an `LED` object can be an RGBW parent, a channel or an LED_CCT object, whose `get(0)` is the colour
  temperature ([05-objects-and-devices.md](05-objects-and-devices.md#lights-and-relays)).
- Keep the handler tiny: no remote calls, no logging per event, no table creation per event. Every value change of a
  registered object costs a queue entry and a coroutine; fades produce many changes (unconfirmed, firmware dump). Count
  calls in a `_G` counter and log the count periodically when you need to know the load.

## Device control sequences

See [05-objects-and-devices.md](05-objects-and-devices.md) for ranges, indexes and the proven LED sequence. Never
replace a proven sequence by a single method that "should do the same".

## Forbidden

- Own endless loops (`while true do`), busy waiting, long `for` loops in handlers.
- `os`, `io`, `debug`, `bit32`, `require`. Avoid `load`, `loadfile` and `dofile`: they load code at run time that
  neither the generator nor `luac` checks (`oml_lint` warns).
- Raw generated forms (`obj:get/set/execute/add_event`, `setVar`, `getVar`) without a RAW-ALLOWED header line.
- `OBJECT.equal`, internal names (`lua_timer_*`, `_fresk`, `luaHlp_*`). Avoid `OBJECT:new`: an object created by a
  script is unknown to OM (`oml_lint` warns).
- Persisting runtime addresses, flags or locks.
- Editing `main.lua`, `om.lua`, `user.lua`, `CONFIG.JSON`, `system-gm.json`, `properties.xml`.
- Service console commands that change anything on a controller ([11-safety.md](11-safety.md)).
