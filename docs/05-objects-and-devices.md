# Objects and devices

Behaviour of the object classes used most often; each statement carries its own trust label. Indexes depend on the
module interface (module type and module firmware), not on the controller firmware: a 1.0 dimmer module numbers its
methods differently, a Wi-Fi relay's `Switch()` takes no argument, a 1.0 RGB module has no `WhiteValue` and no
`SetMaxValue` (from OM code). The tables hold the indexes of the 2.0 modules of a reference installation; for any
other class, module type or module firmware take them from the project's `system-gm.json` (per object: `methods`
with `call` type and index, `embeddedFeatures`, `events`).

Scripts never use the indexed syntax (`obj:execute(i, ...)`, `obj:set(i, v)`, `obj:get(i)`); they call the official
methods and features: `->SwitchOn(...)`, `->SwitchOff(...)`, `->SetValue(...)`, `->Value` (op. 2026-12-01). An index
is internal to the generated code and comes from the interface of the module's firmware version, so the same
`execute(2, ...)` can be another method on another module or after an update. The indexes on this page serve only
to read generated code and to check a script the operator ordered as RAW-ALLOWED
([03-oml-generator.md](03-oml-generator.md), rule 12).

## Value ranges

Aways verify current syntax/ranges in object descriptors in OMP package, they may change.

| Object | Value range | Note |
|---|---|---|
| Dimmer (DIMM) | 0..1 | 0.4 means 40 %. |
| LED channel (LED_CHANNEL) | 0..255 | A normalised 0..1 input must be converted: 0.4 gives 102. |
| Relay (DOUT) | 0 / 1 | |
| RGBW parent (LEDRGB) | 0..255 per colour | `Value` and `MaxValue` of the parent are 0..1 (confirmed in snapshot). |

## Lights and relays

| Class | Type id | Methods (execute) | Features |
|---|---|---|---|
| LED_CHANNEL | 49 | SetValue=0, SwitchOn=1, SwitchOff=2, Switch=3 (confirmed on device) | Value=0 (confirmed on device), MaxValue=2 (confirmed in snapshot) |
| DIMM | 5 | Switch=1, SwitchOn=2, SwitchOff=3 (confirmed on device); execute 0 is `HoldValue`, and `SetValue` is a `set` on feature 0 (confirmed in snapshot) | Value=0 (confirmed on device), MaxValue=3 (confirmed in snapshot) |
| DOUT | 4 | SwitchOff=2 (confirmed on device); Switch=0, SwitchOn=1, `SetValue` a `set` on feature 0 (confirmed in snapshot) | Value=0 (confirmed on device) |
| LEDRGB | 9 | (see system-gm.json) | Value=0, WhiteValue=15 (confirmed on device) |

- `OnValueChange` is event 0 for LED_CHANNEL, LEDRGB, DIMM and DOUT (confirmed on device). Do not assume event 0 for
  other classes.
- A script switches off with `->SwitchOff(...)`; a DOUT takes one argument, a light also a fade time (confirmed on
  device). In generated code the index of `SwitchOff` differs between classes (DOUT and LED_CHANNEL 2, DIMM 3,
  LED_CCT 5, LEDRGB 10) and within one class between module versions (DIMM 3 in eight interfaces, 2 in
  `module_dimm_fv99_0`) (from OM 1.13.1 interfaces). An index copied from another class or version calls another
  method (`execute(0, v)` on a DIMM is `HoldValue`, not `SetValue`).
- `SwitchOn(timeMs, fadeMs)`: the first argument is milliseconds. `SwitchOn(14400)` is 14.4 s, four hours is
  `14400000`, `SwitchOn(0)` means without time limit. `SwitchOn(timeMs)` switches on for that time and then off
  (confirmed on device). `SwitchOff(timeMs)` on a DOUT switches off for that time and then back on (from OM code).
- `SetMaxValue` is a `set` on a feature (MaxValue), not an `execute`. `SetMaxValue(255)` applies to an LED_CHANNEL;
  on an LEDRGB parent `MaxValue` is 0..1.
- Scripts tell objects apart by their OML name and their class in the project (`system.xml`, `system-gm.json`),
  never by probing indexed features at run time (op. 2026-12-01). For the analysis of a RAW-ALLOWED script only:
  feature 15 exists only on the LEDRGB parent of a 2.0 RGBW module; a channel, a dimmer (confirmed on device) and
  the LEDRGB parent of a 1.0 RGB module (from OM code) return `nil`; an LED_CCT object returns `nil` as well.
- LED_CCT (type 72, tunable white, two per module) exists on the RGBW modules LED_RGBW_FM (interface 3) and
  LED_RGBW_DIN (interface 4) (from OM code). It also has technical names starting with `LED`.
  Scripts use its OML methods. In generated code its `Value` is feature 2, feature 0 is the colour temperature
  (2700..6500), `SetValue` is `execute(2)` and `SwitchOff` is `execute(5)` (confirmed in snapshot); a RAW-ALLOWED
  script that finds lights by name pattern must exclude LED_CCT objects, whose feature 0 always looks "on"
  (confirmed on device).
- Drive single-colour strips through the RGBW channel objects (`RGBW1_LED_CHANNEL_01` renamed to its purpose), not
  through the parent's colour methods; only real RGB lamps use the parent object.

### LED brightness sequence (design decision)

For a level above zero on an LED channel the only sequence that gave the right brightness in user tests:

1. `SetMaxValue(pwm)`
2. `SwitchOn(ON_DURATION_MS, LED_FADE_MS)`
3. `SetMaxValue(255)`

The last step restores the limit and did not change the running switch-on in those tests. Do not drop it and do not move
it before `SwitchOn`. For level zero: `SwitchOff(0, LED_FADE_MS)`.

On a Gate the same sequence needs `clu.await` around each step, and every value must first be copied into a user feature
of the Gate (here `paramNumber` and `paramNumber2`, two NUMBER features of the Gate that the toolset adds to the
package; the names are free):

```lua
local LED_FADE_MS = 500          -- fade time
local ON_DURATION_MS = 14400000  -- 4 h
local pwm = 128                  -- level 0..255, computed by the caller in real code
Gate_HTTP->paramNumber = pwm
clu.await(CLU221000001->led_living->SetMaxValue(Gate_HTTP->paramNumber))
Gate_HTTP->paramNumber = LED_FADE_MS
Gate_HTTP->paramNumber2 = ON_DURATION_MS
clu.await(CLU221000001->led_living->SwitchOn(Gate_HTTP->paramNumber2, Gate_HTTP->paramNumber))
clu.await(CLU221000001->led_living->SetMaxValue(255))
```

## Digital inputs and buttons

A digital input of a 2.0 module raises `OnValueChange` (event 0; `OnChange` on 1.0 modules), `OnSwitchOn`,
`OnSwitchOff`, `OnShortPress`, `OnLongPress`, `OnHold`, `OnClick` (events 0..6, confirmed in snapshot). Timing from
OM's interface hints (from OM code): `OnClick` for a press shorter than 500 ms; `OnHold` first after `HoldDelay`
(default 500 ms), then every `HoldInterval`; `OnShortPress` for 500..2000 ms; `OnLongPress` from 2000 ms. A press
therefore raises `OnSwitchOn` and `OnValueChange` plus either `OnClick` or `OnHold` with `OnShortPress` or
`OnLongPress`. A reference installation logged a click action and a hold action of one button within the same
second; whether that was one press or two is unconfirmed. When one button both toggles a light (`OnClick`) and does
something else on hold, the hold handler may see the light's old state if the switch-off raised by the click is
processed after it (unconfirmed). A short "blink" computed from the current state is then invisible. If it matters,
delay the second action with a countdown Timer.

## Presence sensor (virtual object)

Features: `Timeout` (s), `State`, `PresenceDetected`, `TimeFromLastPresence`, `DetectionDelay` (s: how long
`DetectPresence` is ignored after `Locked` changes from 1 to 0, not a delay before detection), `Locked`, `Mode`.
Methods: `Start`, `Stop`, `DetectPresence`, `UndetectPresence`, `SwitchLocked`, `SetLocked`, `SetTimeout` (s),
`SetDetectionDelay` (s), `SetMode`. Limit: 64 per main CLU (from OM code).

- Mode 0 (impulse): `DetectPresence` holds `PresenceDetected` for `Timeout`.
- Mode 1 (state): presence holds until `UndetectPresence`, then `Timeout` runs.
- `Locked = 1` holds `PresenceDetected` at 1.
- `OnSwitchOn` fires only on the change 0 to 1, `OnSwitchOff` only on 1 to 0. `DetectPresence` on a presence that is
  already 1 raises nothing; `UndetectPresence` on a presence at 0 raises nothing.
- The state of a presence object after a restart depends on its configuration (op. 2026-11-30); do not assume 0.
  Anything that was switched on through `OnSwitchOn` (a thermostat holiday mode, a light with `SwitchOn(0)`) is
  switched off only by a 1-to-0 change. After start, compare such state with the presence and fix it (see the
  thermostat section). A user feature that mirrors a presence keeps its value across a restart only when "persist"
  is set in OM.
- `OnInit` writes `State` from the project (OM's default is 1, running), so a presence configured as running needs no
  `Start()` after a restart (from OM code, confirmed in snapshot). Calling `Start()` in `onInit` keeps the state
  independent of the project setting (design decision).

## Thermostat (virtual object)

Features include `Source` (a feature descriptor, for example `CLU221000001->tempLiving->Value`), `Control` (output),
`OutputType`, `PointValue`, `HolidayModeValue`, `Hysteresis`, `State`, `ControlDirection`, `Mode`, `Data`
(schedule), `Min`, `Max`, `TargetTemp`, `CurrentTemp`. Events include `OnChange`, `OnStart`, `OnStop`, `OnOutOn`,
`OnOutOff`, `OnHolidayModeOn`, `OnHolidayModeOff`.

Methods (Thermostat, call type): `Start` execute 0, `Stop` execute 1, `IncreaseDegree` execute 2, `DecreaseDegree`
execute 3, `HeatUp(value, time)` execute 4 (value 0..15 °C, time in minutes, from OM code), `HolidayModeStart` execute
5, `HolidayModeStop` execute 6, `AutoModeStart` execute 7, `AutoModeStop` execute 8; `SetSource` set 0, `SetControl` set
1, `SetOutputType` set 2, `SetPointValue` set 3, `SetHolidayModeValue` set 4, `SetHysteresis` set 5, `SetState` set 6,
`SetControlDirection` set 7, `SetMode` set 8, `SetData` set 9, `SetMin` set 10, `SetMax` set 11. `Mode` values: 0 point
value, 1 holiday, 2 automatic (schedule), 3 heat-up.

- A Source bound to an object feature follows that object's event 0. A Source bound to a user feature is Lua text
  (`getVar("tempLiving")`, confirmed in snapshot) that the firmware evaluates about once a second while the
  thermostat runs; a result that is not a number is taken as 0 °C, so a `nil` feature makes the thermostat heat
  (firmware dump 5.13, unconfirmed on current firmware).
- To control from a calculated value, write the value into a user feature
  and set that feature as `Source` (`CLU221000001->tempLiving->Value`). The feature's default (or its stored value
  when "persist" is set) is what the thermostat sees after a restart until the first calculation; keep the first
  calculation early.
- `OnInit` writes `Source`, `Control`, `OutputType`, `PointValue`, `HolidayModeValue`, `Hysteresis`,
  `ControlDirection`, `Data` (the schedule), `Min` and `Max` from the project at every start; it does not write
  `State` or `Mode` (confirmed in snapshot). Whether `Mode` survives a restart is unconfirmed. To keep holiday mode
  consistent with the windows, two patterns are used (design decision): after start, run `HolidayModeStop` and
  `AutoModeStart` for every thermostat whose window presence is 0; and in a nightly reset, stop holiday mode on all
  thermostats, set mode 2, then start holiday mode again for every thermostat whose window presence is 1 (the presence
  will not raise a new `OnSwitchOn`).
- Because `OnInit` writes the project's `Data` at every start (confirmed in snapshot), a schedule changed at run time
  does not survive a restart unless the firmware ignores that write (unconfirmed).
- In automatic mode (`Mode` 2) the thermostat follows the schedule in `Data`, not `PointValue` (from OM code, not
  confirmed on device). When asked for the
  set temperature, report the schedule of thermostats kept in mode 2 (design decision).
  `python3 -I tools/omp.py thermostats <package>` prints every thermostat's settings and its decoded schedule.
- A package shows only the project values. Methods such as `SetHysteresis` and `SetData` change a value at run time
  (from OM code); whether a value changed that way survives a restart is unconfirmed (see the `OnInit` write
  above). When the user reports a value other than the package's, ask whether it was changed at run time.

### Thermostat schedule (`Data`)

- `Data` holds 7 days of 96 slots of 15 minutes, Sunday first and Saturday last (the stored order; OM's editor lists
  Monday first); slot 0 of a day is 00:00-00:15 (from OM code). Each slot is two characters of a 90-character
  alphabet (`0-9`, `a-z`, `A-Z`, then space and `` !#$()*+,-./:;<=>?@[]^_`{|}~ ``), read as first index x 90 + second
  index, a number 0..8099 (from OM code).
- OM's schedule editor shows a slot as `Min` + number x (`Max` - `Min`) / 8100 (from OM code; confirmed in snapshot
  with `Min` 0 and `Max` 30 against two operator-set values: `)J` is 22.5 °C, `*A` is 22.8 °C). OM's empty schedule
  has 5399 in every slot and the suffix `+00:~~` (from OM code).
- After the 1344 slot characters OM writes a suffix computed from `Max` alone, never from `Min` (from OM code): for
  `Max` from 1 up to below 8100 it is `+`, `00`, `:`, then 8100 / `Max` truncated to an integer (8100 itself is
  written as 8099); `+00:30` for `Max` 30. Other `Max` values give `-` or `*` forms. Reading the suffix as offset 0
  and divide by that number matches the confirmed values; how the controller uses it is unconfirmed.
  `omp.py thermostats` names slots where that reading and the editor formula differ by more than 0.05 °C (with
  `Min` other than 0, with a `Max` that does not divide 8100, or with OM's empty schedule).

## Timer, Calendar (virtual objects)

- Timer: `Start`, `Stop`, `SetTime(ms)`; `Mode` 0 countdown (one event), interval mode repeats; event `OnTimer`. On
  the main CLU the timer also has `Pause` (execute 2) and `Value` (ms left); the Gate timer has neither. Limit 64 per
  main CLU; OM sets no limit for timers, HTTP listeners and HTTP requests on a Gate HTTP (from OM code).
- Calendar: `Start`, `Stop`, rule in cron-like form set in OM; event `OnCalendar`.
- `OnInit` writes only a timer's time and mode, so a timer is stopped after a start until a script starts it
  (confirmed in snapshot); for a calendar `OnInit` writes only the rule and the state after a restart is unknown.
  Start timers and calendars in `onInit` (design decision).

## User features

- Types in OM's user-feature window: NUMBER, STRING, BOOLEAN and OTHER (from OM code); each has an initial value
  and a persist flag. OM accepts as initial value: for NUMBER only digits, `.` and `-` that form a number (no
  exponent, no spaces, not empty); for BOOLEAN exactly `true` or `false`; for a persistent STRING at most 1000
  characters (from OM code). "persist" exists only on a CLU Z-Wave with interface 0x1FF or newer and never for
  OTHER ([01-platform.md](01-platform.md#persistence)); such a feature keeps its value across a restart, any other
  starts with its initial value.
- Read and write through OML (`CLU221000001->name`), which becomes `getVar`/`setVar`. Writing converts by type:
  NUMBER with `tonumber` (text that is not a number becomes `nil`, and a thermostat bound to it sees 0), STRING with
  `tostring`, BOOLEAN with `toboolean` (from OM code).
- `toboolean`: `nil`, `false`, `0`, `"0"` (any text that converts to 0) and `"false"` are false; any other number and
  any other text are true (from OM code).
- A name without a type entry in `_type` is stored without conversion; never create features by writing a new name.

## Storage

`STO99999` is the storage object OM generates for the user features: `execute(4)` for the persistent ones, `execute(2)`
for the others (from OM code). Never call it from scripts; set "persist" on the feature in OM instead.
When adding new storage (named: Cechy użytkownika) You have to pick variable type and add default value. Porject without default value for storage object is wrong.

## HTTP objects (Gate HTTP)

- HttpRequest features: `Host`, `Path`, `QueryStringParams`, `Method`, `RequestType`, `ResponseType`, `Timeout`,
  `RequestHeaders`, `RequestBody`, `ResponseHeaders`, `ResponseBody`, `StatusCode`, `IsActive`. Methods:
  `SendRequest`, `AbortRequest`, `Clear`, setters. Check `IsActive` before reusing a shared request object; check
  `StatusCode` and the type of `ResponseBody` before using data.
- HttpListener features: `Path`, `QueryStringParams`, `Method`, `RequestType`, `RequestHeaders`, `RequestBody`,
  `StatusCode`, `ResponseType`, `ResponseHeaders`, `ResponseBody`; method `SendResponse`; event `OnRequest` (from OM
  code). `RequestBody` is a table only when `RequestType` is JSON, XML or FormData. Respond on every path; no `Clear()`
  after `SendResponse()`.

## SYSTEM.fetchValues (main CLU, confirmed on device)

`SYSTEM.fetchValues({ "featureName", { DIM0001, 0 } })` returns text `values:{...}`, not a table. Numbers are
formatted with two decimals, texts are quoted without escaping (`a"b,c` gives an ambiguous result). Do not parse it as
JSON. Other `SYSTEM` functions (`clientRegister`, `mqttRegister`) look like back-ends of the Grenton protocol, not an
API for own MQTT clients (unconfirmed, firmware dump); do not call them.
