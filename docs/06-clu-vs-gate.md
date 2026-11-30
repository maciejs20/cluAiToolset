# Main CLU versus Gate

A Gate (HTTP, Alarm, Modbus) looks like a controller in OM and runs scripts the same way, but its run time is
different. Code that works on the main CLU can fail on a Gate without any error at send time. Check this table
whenever a script runs on a Gate or talks to one.

| Topic | Main CLU (Z-Wave, hardware type 0x13) | Gate (hardware type 0x12) |
|---|---|---|
| Own objects | TF-Bus modules, Z-Wave devices, virtual objects (timers, thermostats, presence, calendars, ...) | Integration objects: HTTP listener and requests (Gate HTTP), alarm zones (Gate Alarm), Modbus (Gate Modbus), timers |
| Lua libraries | `string`, `table`, `math`, `coroutine`, `utf8`, `package` (confirmed on device) | library names report `metafunc`; confirmed on device: `tostring`, `tonumber`, `type`, `pairs`, `ipairs`, `#`, `pcall`, `rawget`/`rawset`, `collectgarbage`, `json.decode` (under `pcall`), `string.format/sub`, `table.insert/concat`; `package`, `os`, `bit32` absent, `require` works; anything else (also `string.match/len`, `math.floor/abs`): test first |
| `clu` object | not used | special firmware object; only `clu.await` is confirmed; do not iterate it |
| Numbers | double precision | single precision (`float_epsilon` 1.19e-07, confirmed on device); large values such as Unix time lose seconds (unconfirmed: about 128 s resolution at 1.7e9) |
| Time features | `LocalTime`, `Hour`, `Minute`, `Day`, `DayOfWeek`, `Uptime`; no `UnixTime`, no `ResetReason` | `UnixTime`, `LocalTime`, `Date`, `Time`, `Uptime`, `ResetReason`; no `Hour`, `Minute`, `Day`, `DayOfWeek`, `Month`, `Year` (from OM code) |
| Lua memory in use (`collectgarbage("count")`) | about 0.6 to 1.1 MB | about 130 KB (Gate HTTP), about 54 KB (Gate Alarm) |
| Generated objects | `OBJECT:new(...)` | `GATE:new(...)` for its own objects (HTTP listener, request, timer), `OBJECT:new(1, ...)` for the proxies of other controllers |
| `main.lua` | ends with an explicit `SYSTEM.Loop()` loop | no explicit loop in `main.lua` (from OM code); the run time differs |
| Start-up script | called at the end of the generated `OnInit` function (event 0) | the OnInit event OM offers has index 1; its commands run in a separate handler, not inside the generated `OnInit` function (from OM code, confirmed in snapshot) |
| Order of remote calls | not guaranteed without waiting | use `clu.await(...)` for each order-dependent remote call (op. 2026-11-30); it waits at most 800 ms (Grenton knowledge base) |
| Logging | `logInfo`, `logWarning`, `logError`, `logDebug`; level `TelnetLogLevel` (feature 31 on type CLU_ZWAVE_2, confirmed in snapshot; older CLU types have no such feature, from OM code) | `logInfo` confirmed on device; level `TelnetLogLevel` (feature 23, confirmed in snapshot) |
| Persistent user features | yes from interface version 0x1FF (storage object `STO99999`) | no: OM offers no "persist" option and writes no storage code, so a user feature starts at its initial value after a restart (from OM code) |
| `om.lua` | object declarations | also the controller line `GATE:new(5000, ...)` with the Wi-Fi SSID and password from the project in clear text (from OM code; empty when not set): a secret; Wi-Fi devices have the same line |

## Consequences for code

1. Do not port a main CLU helper to a Gate without testing it on that Gate, except for the functions confirmed on
   device listed above.
2. On a Gate check optional base functions before use (`if type(math.floor) ~= "function" then ... end`, under
   `pcall` because the library names are not tables) and define the behaviour without them.
3. A Gate reading a main CLU feature gets a simple value, `"error"` on timeout, or `nil` when the context cannot
   yield. Convert with `tonumber` and handle `nil` explicitly.
4. Each controller restarts independently (configuration send, fault). Lua state kept on one controller about the
   other (caches, last sent values) is stale after the other one restarts, and a Gate restart clears the Gate's own
   `_G`.
5. Wi-Fi devices (hardware types 0x21, 0x22, 0x23, 0x29) appear as controllers too; OM treats them as Gate-class
   controllers (from OM code) and they have a reduced environment like a Gate. Scripts on them are allowed (design
   decision, op. 2026-11-30) under the same rules as on a Gate.

Rules for parameters of remote calls are in [04-writing-scripts.md](04-writing-scripts.md#calling-another-controller).
