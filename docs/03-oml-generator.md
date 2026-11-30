# OML and the Object Manager generator

Scripts in Object Manager (OM) are Lua 5.3 with an extra notation, OML: `Controller->object->Method()`. The
controller never sees OML. When the configuration is sent, OM translates every script into plain Lua that calls
objects by technical name and numeric index. Everything on this page is from OM code (OM 1.13.1 behaviour), checked
with the real generator, unless marked otherwise.

## How a script is translated

1. The script is split at line breaks. Every line is trimmed and gets exactly one leading tab: the source indentation
   is lost (also inside multi-line `[[ ]]` strings, whose content therefore changes).
2. Quoted string literals are replaced by placeholders before parsing, so `->` or `=` inside `"..."` or `'...'` is
   safe. A long
   string `[[...]]` is not protected: OML inside it is translated.
3. A line without `->` outside quotes is copied unchanged.
4. In a line with `->` the first OML path is found with the pattern `name->name` or `name->name->name` (the last part
   may end with `%`). Spaces around `->` make OM refuse the line. Text before and after the path is translated in
   turn.
5. The path is a call when `(` follows (a space before `(` is allowed), an assignment when `=`, `+=`, `-=`, `*=` or
   `/=` follows (not `==`, `<=`, `>=`, `~=`), otherwise a read.
6. A line that cannot be translated (unknown controller, object, feature, method or script; `->` in a comment that
   is not a valid OML path; wrong form) makes the controller's configuration invalid: the Send command stops with
   "contains errors in the configuration. Configuration will not be sent" (OM refused such sends, confirmed on
   device, operator report 2026-11-30). The generator's error names the instruction; whether the Send dialog shows
   it is unconfirmed. Nothing is silently dropped.
7. OM never checks Lua syntax. Generated code that does not compile is sent as it is. Every generated script must
   pass `luac -p` (`tools/check_generated.py`).

| OML in the script | Generated Lua |
|---|---|
| `local h = CLU221000001->Hour` (built-in feature of the own controller) | `local h = CLU221000001:get(11)` |
| `CLU221000001->lamp_kitchen->SwitchOn(0)` | `DOU1234:execute(1, 0)` |
| `CLU221000001->dim_hall->Value` | `DIM0001:get(0)` |
| `CLU221000001->lamp_kitchen->Value = 1` | `DOU1234:set(0, 1)` |
| `CLU221000001->thermo_living->SetPointValue(21.5)` (call type `set`) | `THE0001:set(3, 21.500)` |
| `CLU221000001->tempLiving` (user feature, read) | `getVar("tempLiving")` |
| `CLU221000001->tempLiving = x` (user feature, write) | `setVar("tempLiving", x)` |
| `CLU221000001->tempLiving += 1` | `setVar("tempLiving", getVar("tempLiving")+1)` |
| `CLU221000001->calcTemp()` (script without arguments) | `calcTemp(nil)` |
| `CLU221000001->calcTemp(1)` (script with three parameters) | `calcTemp(1, nil, nil)` |
| `CLU221000001->volt_in->Value%` (feature named `Value%`) | `POW0001:get(1)` |
| `local lamp = CLU221000001->lamp_kitchen` (the object itself, no feature) | refused: "Incorrect instruction" |

Reading a user feature, a built-in controller feature or the result of a method or script call into a local works;
a bare object reference does not (op. 2026-11-30, checked with the real generator).

Calls to another controller are described in [Remote calls](#remote-calls).

## Rules for script sources

Breaking one of these either blocks the send or produces code that is wrong at run time. `tools/oml_lint.py`
checks the ones a program can check.

1. Keep OML paths whole: never split a path across lines, never put spaces around `->`.
2. No `->` in any comment, also not inside `--[[ ]]` and not after code on the same line. The generator translates
   OML inside comments: a path that is not valid for the project blocks the send, a valid one is translated inside
   the comment. Neither is useful.
3. An assignment to an OML path takes the rest of the line as its value, up to the first unbalanced `)`. Write every
   assignment to an OML path alone on its line:
   - `if x then CLU221000001->tempLiving = 1 end` becomes `setVar("tempLiving", 1 end)`: a syntax error;
   - `CLU221000001->tempLiving = 1; y = 2` and `CLU221000001->tempLiving = 1;` break the same way;
   - a value continued on the next line breaks;
   - a comment after the value: `CLU221000001->tempLiving = 1 -- note` becomes `setVar("tempLiving", 1 -- note)`,
     a syntax error; the same with an object feature is refused by OM.
   Two reads or two calls on one line translate correctly; one OML command per line is still the clearest form
   (a style rule; `oml_lint` warns).
4. Compound operators are copied without parentheses: `CLU221000001->t *= 1 + 2` becomes `getVar("t")*1 + 2`, and
   `-= -1` becomes `getVar("t")--1`, which starts a comment. Use plain assignment with an explicit expression.
   `%=`, `^=` and `..=` are not operators of OML; they produce invalid Lua that OM accepts.
5. `->Value` after a user feature is accepted only as a whole argument or as a whole assigned value; avoid it.
6. A string literal that ends up in a remote call (see below) must not contain a backslash: `\\` and `\n` produce
   invalid code, while `\"` and `\t` work. Avoid backslashes in such strings.
7. A placeholder-like text `"#0#"` in a line with OML collides with the generator's own placeholders.
8. Names of scripts, parameters, user features and objects match `^[A-Za-z_][A-Za-z0-9_]*` (whole name): ASCII
   letters, digits and underscore, not starting with a digit, not only underscores. No length limit was found.
9. Reserved names (compared without regard to case, 74 entries): Lua keywords and standard globals (`and break do else
   elseif end false for function if in local nil not or repeat return then true until while _G _VERSION arg assert
   collectgarbage coroutine debug error getmetatable io ipairs jit load loadfile math module next os package pairs
   pcall print rawequal rawget rawset require select setmetatable string table tonumber tostring type unpack xpcall
   boolean number thread userdata`) and `toboolean`, `setVar`, `getVar`, `OnInit`, `STO99999`, `_type`, `goto`,
   `Discovered CLU`, `Object Manager`, `Visual Builder`, `myGrenton`, `this`, `log`, `value`. OM checks this list
   for object names only; the generator copies `local value = 1`, `local log`, `local this` or `load(...)` in a script
   unchanged (op. 2026-11-30), so `oml_lint` only warns about them. A script function or global that overwrites a
   global of the generated code or of Lua (`setVar`, `OnInit`, `print`) is an error. The folder
   labels of the OM interface language (English `Scripts`, `Applications`, Polish `Skrypty`, `Aplikacje`) and names
   of existing tree objects are refused as well; the toolset refuses the English and Polish labels in every case.
10. Uniqueness: a module object or controller name must not exist anywhere in the project. The same user feature
    name may exist on two controllers (each controller is a separate Lua state; confirmed in snapshot,
    op. 2026-11-30), but not twice on one. A script name must not be a feature, object or script of its controller
    or the controller name (and not equal to a controller method name written in lower case); the toolset is stricter
    and keeps script names unique in the whole project. Parameter names are unique within the script and not a
    feature of the controller.
11. User features are plain Lua globals. A script global or function with the same name overwrites the feature.
    `setVar` uses a global named `t` internally, so never use a global `t`.
12. Use OML names in production code. Raw `obj:get/set/execute(index)` is for diagnostics; in production only with
    the operator's consent and with indexes from the device interface of the exact firmware version.
13. Stay with the forms the generator emits (`get`, `set`, `execute`, `setVar`, `getVar`); OM can map only these back
    when it reads a configuration from a controller.

## `this`

`this` means the controller the line runs on, but only for the controller's built-in features and methods
(`this->Uptime`, `this->SetDateTime(...)`). `this->userFeature`, `this->script()` and `this->object->...` are refused.
Inside the arguments of a remote call `this` means the target controller.

## Numbers

Only literal numeric arguments of methods with a NUMBER parameter are rounded: to 3 decimal places, half up, with a
trailing `.000` removed (`1.23456` gives `1.235`, `2.0` gives `2`, `-2.5` gives `-2.500`, `1.0005` gives `1` because
the double is 1.000499...). An exponent literal is written out (`1.5e3` gives `1500`). The rounding applies also
inside remote calls and in event commands (`SetValue(0.5)` gives `0.500`). Hexadecimal literals and strings are
kept. Values assigned to features, script arguments, user features and parameter defaults are copied unchanged.

## Methods: `set` or `execute`

The device interface of the controller's firmware version defines every method with a call type:

- call type `set`: `obj:set(<feature index>, value)`; the method name and the feature are linked
  (`SetPointValue(21.5)` gives `THE0001:set(3, 21.500)`);
- call type `execute`: `obj:execute(<method index>, a1, a2, ...)` (`HeatUp(2, 30)` gives `THE0001:execute(4, 2, 30)`).

Feature indexes and method indexes are separate numberings that overlap. The same method name can have a different
call type in another module version: `SetValue(0.5)` on one dimmer module gives `set(0, 0.500)`, on an RGBW module
`execute(0, 0.500)`.

Arguments: extra arguments are dropped without a warning (`SwitchOn(1000, 5)` gives `execute(1, 1000)`); a missing
required argument of a method with two or more parameters is refused; an empty call of a one-parameter method
(`SwitchOn()`) gives `execute(1, )`, invalid Lua that OM accepts; STRING arguments of methods are neither quoted nor
checked; an optional parameter (for example a ramp time) can be left out.

The generator takes indexes from OM's device interface files for the controller's firmware and hardware type and
version, not from `system-gm.json` (that file is an export OM writes; it is useful to read indexes, it does not
drive generation).

## Script parameters

```lua
function calcTemp(sensor,val)
--ARG sensor="default"
--BEGIN_INIT
	if sensor == nil then
		sensor = "default"
	end
--END_INIT
	-- script body
end
```

- Parameter types in OM: STRING, NUMBER, BOOLEAN. A parameter with a default gets an `if p == nil` block; a parameter
  with an empty default stays `nil` when not passed.
- A STRING default is put in quotes without escaping: a default with `"` or `\` breaks the script.
- NUMBER and BOOLEAN defaults are copied as typed.
- Calls are padded with `nil` for missing arguments; extra arguments are kept; named arguments work
  (`calcTemp(val=7, sensor="a")` gives `calcTemp("a", 7)`), but anything starting with `<param>=` is taken as a name
  (`calcTemp(sensor==1)` breaks). The caller never fills in defaults; the called script does.

## Event commands

Each command of an event is one OML line, translated on the controller that owns the event. The event handler is a
function without parameters (`EventsFor_<object>_<index>()`), so event arguments never reach the commands. The OM
editor allows 4 commands per event (1 when edited from a Visual Builder component); the generator itself has no
limit, and a real project held an event with 5 commands. The toolset writes at most 4 and `omp.py check` warns about
more (op. 2026-11-30): move such commands into a script. Put logic into a script and let the event call it with
literal arguments.

## Remote calls

A call, read or write that names another controller is turned into Lua text that runs on the target:
`<target>:execute(0, "<text>")`. The generator never sends a value: every argument and every assigned value is
copied as source text and translated in the context of the target controller.

| Source on the main CLU (target: Gate) | Text run on the Gate | Result |
|---|---|---|
| `Gate_HTTP->level = 5` | `setVar("level", 5)` | works |
| `Gate_HTTP->level = x` (local variable) | `setVar("level", x)` | wrong: the Gate reads its own global `x` (normally `nil`) |
| `Gate_HTTP->level = x + 1` | `setVar("level", x + 1)` | wrong; run-time error on the Gate when `x` is `nil` |
| `Gate_HTTP->level = CLU221000001->tempLiving` | `setVar("level", CLU221000001:execute(0, "getVar(\"tempLiving\")"))` | the Gate reads the value back from the main CLU when it runs the call |
| `Gate_HTTP->level = Gate_HTTP->other` | `setVar("level", getVar("other"))` | works, local on the Gate |
| `Gate_HTTP->send(1, "a")` | `send(1, "a")` | works |
| `Gate_HTTP->send(p)` (script parameter `p`) | `send(p, nil)` | wrong: `p` is unknown on the Gate |
| `Gate_HTTP->timer1->SetTime(x)` | `TIM0001:set(0, x)` | wrong |
| `local r = Gate_HTTP->level` | caller: `local r = CLU521000001:execute(0, "getVar(\"level\")")` | remote read |

Consequences:

- Literals and OML paths of the target controller work.
- Local variables, script parameters and expressions with caller-side values are sent as text and evaluated on the
  target, where they do not exist. OM gives no warning.
- To hand a run-time value to another controller, copy it first into a user feature of the calling controller and
  pass that feature as the argument or value: on the Gate `Gate_HTTP->level = x`, then
  `CLU221000001->dim_hall->SetValue(Gate_HTTP->level)`. The target reads the feature back from the caller when it runs
  the call (one extra request per such argument; confirmed in snapshot). The value is read at that moment
  (unconfirmed), so do not change the feature until the call has completed (`clu.await` on a Gate when the order
  matters). Any OML path of the caller works the same way (for example `->Value` of an object). The names of these
  features are free; the toolset adds them to the package (NUMBER or STRING).
- The read-back can fail; the receiving side then stores `nil` or `"error"` (unconfirmed). Readers must treat `nil`
  as "no value".

Run-time behaviour of remote calls is in [01-platform.md](01-platform.md#remote-calls-between-controllers).

## Generated files

- `main.lua` (main CLU): `require "user"` and `require "om"` with garbage collection around them, `checkAlive()`,
  `SYSTEM.Init()`, then an endless `SYSTEM.Loop()`. On a Gate `main.lua` ends after `SYSTEM.Init()`.
- `user.lua`: one function per script. No script runs when the file loads.
- `om.lua` (main CLU), in this order: firmware and hardware header; the storage object `STO99999`; `_type = {}`; the
  own controller and a proxy for every other controller (`OBJECT:new(1, ...)`); virtual objects; modules
  (`mm_<serial>`); IO objects with `-- NAME_IO <friendly>=<technical>` comments; user features as globals with
  `_type` entries; `toboolean`, `setVar`, `getVar`; event handlers with `add_event`; `function OnInit()` that sets
  the initial values of controller, module and virtual object features (a thermostat Source bound to a user feature
  is stored as Lua text, for example `getVar("tempLiving")`) and then runs the OnInit event commands (the start-up
  script); `add_event(0, OnInit)`; finally, at load time, `STO99999:execute(4, "<feature>")` for each persistent
  user feature and `STO99999:execute(2, "<feature>")` for each other one (meaning of method 2 unconfirmed).
- `om.lua` on a Gate: objects via `GATE:new` (HttpRequest 121, HttpListener 120, Timer 6), no storage object, and
  the controller line with its network settings including the Wi-Fi password in clear text (empty when the project
  sets none). Treat a Gate's `om.lua`
  as a secret.
- Objects of an inactive module are declared with `--INACTIVE`; event commands that target them are prefixed the same
  way; script lines are not changed.
