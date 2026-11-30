# Main CLU versus Gate

A Gate (HTTP, Alarm, Modbus) looks like a controller in OM and runs scripts the same way, but its run time is
different. Code that works on the main CLU can fail on a Gate without any error at send time. Check this table
whenever a script runs on a Gate or talks to one.

| Topic | Main CLU (Z-Wave, hardware type 0x13) | Gate (hardware type 0x12) |
|---|---|---|
| Own objects | TF-Bus modules, Z-Wave devices, virtual objects (timers, thermostats, presence, calendars, ...) | Integration objects: HTTP listener and requests (Gate HTTP), alarm zones (Gate Alarm), Modbus (Gate Modbus), timers |
| Lua libraries | `string`, `table`, `math`, `coroutine`, `utf8`, `package` (confirmed on device) | library names report `metafunc`; confirmed on device: `tostring`, `tonumber`, `type`, `pairs`, `#`, `pcall`, `rawget`/`rawset`, `json.decode` (under `pcall`), `string.format/match/sub/len`, `table.insert`, `math.floor/abs`; anything else: test first |
| `clu` object | not used | special firmware object; only `clu.await` is confirmed; do not iterate it |
| Numbers | double precision | single precision (`float_epsilon` 1.19e-07, confirmed on device); large values such as Unix time lose seconds (unconfirmed: about 128 s resolution at 1.7e9) |
| Time features | `LocalTime`, `Hour`, `Minute`, `Day`, `DayOfWeek`, `Uptime`; no `UnixTime`, no `ResetReason` | `UnixTime`, `LocalTime`, `Date`, `Time`, `Uptime`, `ResetReason`; no `Hour`, `Minute`, `Day`, `DayOfWeek` |
| Lua memory in use (`collectgarbage("count")`) | about 0.6 to 1.1 MB | about 130 KB (Gate HTTP), about 54 KB (Gate Alarm) |
| Generated objects | `OBJECT:new(...)` | `GATE:new(...)` for its own objects (HTTP listener, request, timer), `OBJECT:new(1, ...)` for the proxies of other controllers |
| `main.lua` | ends with an explicit `SYSTEM.Loop()` loop | no explicit loop in `main.lua`; the run time differs |
| Order of remote calls | not guaranteed without waiting | use `clu.await(...)` for each order-dependent remote call |
| Logging | `logInfo`, `logWarning`, `logError`, `logDebug`; level `TelnetLogLevel` (feature 31, confirmed in snapshot) | `logInfo` confirmed on device; level `TelnetLogLevel` (feature 23, confirmed in snapshot) |
| Persistent user features | yes (storage object `STO99999`) | no: "persist" has no effect |
| `om.lua` | object declarations | also the Wi-Fi settings with the password in clear text: a secret |

## Consequences for code

1. Do not port a main CLU helper to a Gate without testing it on that Gate, except for the functions confirmed on
   device listed above.
2. On a Gate check optional base functions before use (`if type(rawget) ~= "function" then ... end`) and define
   the behaviour without them.
3. A Gate reading a main CLU feature gets a simple value, `"error"` on timeout, or `nil` when the context cannot
   yield. Convert with `tonumber` and handle `nil` explicitly.
4. Each controller restarts independently (configuration send, fault). Lua state kept on one controller about the
   other (caches, last sent values) is stale after the other one restarts, and a Gate restart clears the Gate's own
   `_G`.
5. Wi-Fi devices appear as controllers too and have a reduced environment like a Gate.

Rules for parameters of remote calls are in [04-writing-scripts.md](04-writing-scripts.md#calling-another-controller).
