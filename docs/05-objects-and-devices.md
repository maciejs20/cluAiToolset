# Objects and devices

Behaviour of the object classes used most often; each statement carries its own trust label. Indexes in the tables are
confirmed on a main CLU with firmware 5.15; for any other class or firmware take them from the project's
`system-gm.json` (per object: `methods` with `call` type and index, `embeddedFeatures`, `events`).

## Value ranges

| Object | Value range | Note |
|---|---|---|
| Dimmer (DIMM) | 0..1 | 0.4 means 40 %. |
| LED channel (LED_CHANNEL) | 0..255 | A normalised 0..1 input must be converted: 0.4 gives 102. |
| Relay (DOUT) | 0 / 1 | |
| RGBW parent (LEDRGB) | 0..255 per colour | `Value` and `MaxValue` of the parent are 0..1 (confirmed in snapshot). |

## Lights and relays (confirmed on device)

| Class | Type id | Methods (execute) | Features |
|---|---|---|---|
| LED_CHANNEL | 49 | SetValue=0, SwitchOn=1, SwitchOff=2, Switch=3 | Value=0, MaxValue=2 |
| DIMM | 5 | Switch=1, SwitchOn=2, SwitchOff=3 | Value=0, MaxValue=3 |
| DOUT | 4 | Switch=0, SwitchOn=1, SwitchOff=2 (`SetValue` is a `set` on feature 0) | Value=0 |
| LEDRGB | 9 | (see system-gm.json) | Value=0, WhiteValue=15 |

- `OnValueChange` is event 0 for LED_CHANNEL, LEDRGB, DIMM and DOUT. Do not assume event 0 for other classes.
- Raw switch-off calls: `LED0001:execute(2, 0, fadeMs)`, `DIM0001:execute(3, 0, fadeMs)`, `DOU0002:execute(2, 0)`
  (a DOUT takes one argument, no fade).
- `SwitchOn(timeMs, fadeMs)`: the first argument is milliseconds. `SwitchOn(14400)` is 14.4 s, four hours is
  `14400000`, `SwitchOn(0)` means without time limit. `SwitchOn(timeMs)` switches on for that time and then off
  (confirmed on device). `SwitchOff(timeMs)` on a DOUT switches off for that time and then back on (from OM code).
- `SetMaxValue` is a `set` on a feature (MaxValue), not an `execute`. `SetMaxValue(255)` applies to an LED_CHANNEL;
  on an LEDRGB parent `MaxValue` is 0..1.
- `get(15)` returns a value only on an LEDRGB parent; a channel or dimmer returns `nil` (confirmed on device). This
  distinguishes an RGBW parent from its channels at run time, but not from an LED_CCT object.
- LED_CCT (type 72, tunable white on an RGBW module with newer firmware) also has technical names starting with `LED`
  and no feature 15. Its `Value` is feature 2, `get(0)` returns the colour temperature (2700..6500), `SetValue` is
  `execute(2)` and `SwitchOff` is `execute(5)` (confirmed in snapshot). Code that finds lights by name pattern must
  exclude LED_CCT objects or handle them by class; `get(0)` on them always looks "on".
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
Gate_HTTP->paramNumber = pwm
clu.await(CLU221000001->led_living->SetMaxValue(Gate_HTTP->paramNumber))
Gate_HTTP->paramNumber = LED_FADE_MS
Gate_HTTP->paramNumber2 = ON_DURATION_MS
clu.await(CLU221000001->led_living->SwitchOn(Gate_HTTP->paramNumber2, Gate_HTTP->paramNumber))
clu.await(CLU221000001->led_living->SetMaxValue(255))
```

## Digital inputs and buttons

A digital input typically raises `OnChange`, `OnSwitchOn`, `OnSwitchOff`, `OnShortPress`, `OnLongPress`, `OnClick`,
`OnHold`. One physical press can raise several of them close together (for example `OnClick` and `OnHold` within the
same second, confirmed on device). When one button both toggles a light (`OnClick`) and does something else on
hold, the hold handler may see the light's old state if the switch-off raised by the click is processed after it
(unconfirmed). A short "blink" computed from the current state is then invisible. If it matters, delay the second
action with a countdown Timer.

## Presence sensor (virtual object)

Features: `Timeout` (s), `State`, `PresenceDetected`, `TimeFromLastPresence`, `DetectionDelay` (s), `Locked`, `Mode`.
Methods: `Start`, `Stop`, `DetectPresence`, `UndetectPresence`, `SwitchLocked`, `SetLocked`, `SetTimeout` (s),
`SetDetectionDelay` (s), `SetMode`. Limit: 64 per controller (from OM code).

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
- Start presence objects in `onInit` (`Start()`).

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

- The thermostat reads its `Source` itself, about once a second (unconfirmed). A Source bound to a user feature is
  evaluated as Lua text (confirmed in snapshot); a result that is not a number is taken as 0 °C (unconfirmed), so a
  `nil` feature makes the thermostat heat.
- To control from a calculated value, write the value into a user feature
  and set that feature as `Source` (`CLU221000001->tempLiving->Value`). The feature's default is what the thermostat
  sees after a restart until the first calculation; keep the first calculation early.
- `OnInit` rewrites `PointValue`, `HolidayModeValue`, `Hysteresis`, `Min` and `Max` from the project at every start
  (confirmed in snapshot). Whether `Mode` survives a restart is unconfirmed. To keep holiday mode consistent with the
  windows, two patterns are used (design decision): after start, run `HolidayModeStop` and `AutoModeStart` for every
  thermostat whose window presence is 0; and in a nightly reset, stop holiday mode on all thermostats, set mode 2,
  then start holiday mode again for every thermostat whose window presence is 1 (the presence will not raise a new
  `OnSwitchOn`).
- Schedules and modes are kept by the firmware in its settings store, and the `Data` value in the project is only the
  initial value (unconfirmed, firmware dump).

## Timer, Calendar (virtual objects)

- Timer: `Start`, `Stop`, `SetTime(ms)`; `Mode` 0 countdown (one event), interval mode repeats; event `OnTimer`.
  Limit 64 per controller (from OM code).
- Calendar: `Start`, `Stop`, rule in cron-like form set in OM; event `OnCalendar`.
- Start timers and calendars in `onInit`.

## User features

- Types in OM: NUMBER, STRING, BOOLEAN (and others); each has a default value and a persist flag. A persistent
  feature keeps its value across a restart (main CLU and Gate, confirmed on device); any other starts with its
  default.
- Read and write through OML (`CLU221000001->name`), which becomes `getVar`/`setVar`.
- `toboolean`: `nil`, `0`, `"0"` (any text that converts to 0) and `"false"` are false; any other number and any
  other text are true (confirmed in snapshot).
- A name without a type entry in `_type` is stored without conversion; never create features by writing a new name.

## Storage

`STO99999` is the storage object generated for persistent features. Never call it from scripts; set "persist" on the
feature in OM instead.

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
