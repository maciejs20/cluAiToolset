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
   is not a valid OML path; wrong form) makes the controller's configuration invalid. OM checks this when the project
   is saved or changed and when a script editor closes, and marks the controller in the tree. The Send command then
   stops with "contains errors in the configuration. Configuration will not be sent"; the dialog names the controller
   and its address, the whole wrong line and the script (or the object and event). Nothing is silently dropped.
   OM refused such sends (confirmed on device, operator report 2026-11-30).
7. OM has no Lua parser: an untranslatable OML line is the only reason it refuses a send. A plain Lua error (a
   missing `end`, an unbalanced bracket) is sent as it is and fails on the controller when the file loads. Every
   generated script must pass `luac -p` (`tools/check_generated.py`); nothing else catches these errors.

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
2. No `->` in any comment, also not inside `--[[ ]]`, not after code on the same line and not in a commented-out
   statement. The generator translates OML paths inside comments: a path with a name that does not exist (also
   `a -> b`, `step 1->2`) makes OM refuse the configuration, a valid one is translated inside the comment (the space
   after a translated read is dropped). `oml_lint` reports every `->` in a comment as an error (design decision,
   op. 2026-11-30): it cannot know which names exist. Write "of" or "to" instead.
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
   letters, digits and underscore, not starting with a digit, not only underscores. A user feature name has at most
   100 characters; OM sets no length limit for the other names.
9. Reserved names (compared without regard to case, 74 entries): Lua keywords and standard globals (`and break do else
   elseif end false for function if in local nil not or repeat return then true until while _G _VERSION arg assert
   collectgarbage coroutine debug error getmetatable io ipairs jit load loadfile math module next os package pairs
   pcall print rawequal rawget rawset require select setmetatable string table tonumber tostring type unpack xpcall
   boolean number thread userdata`) and `toboolean`, `setVar`, `getVar`, `OnInit`, `STO99999`, `_type`, `goto`,
   `Discovered CLU`, `Object Manager`, `Visual Builder`, `myGrenton`, `this`, `log`, `value`, plus the folder labels
   of the OM interface language (English `Scripts`, `Applications`, Polish `Skrypty`, `Aplikacje`). OM checks this
   list for every name it gives (controllers, objects, scripts, script parameters, user features), never for
   identifiers inside script text: the generator copies `local value = 1`, `local log`, `local this` or `load(...)`
   unchanged (checked with the real generator). The toolset refuses these names for everything it creates and
   `oml_lint` warns about them in script text (design decision, op. 2026-11-30); the English and Polish labels are
   refused in every case. A script function or global that overwrites a global of the generated code or of Lua
   (`setVar`, `OnInit`, `print`) is an error.
10. Uniqueness, per kind of name ("ci": compared without regard to case, "cs": case-sensitive):

    | Name of | Must differ from |
    |---|---|
    | user feature | other user features, built-in features and script parameters of the same controller; every tree object of the project (all ci) |
    | script (new or rename) | built-in and user features (ci), methods (method name in lower case), virtual objects and IO (cs) and scripts (ci) of its controller; the controller name (cs) |
    | virtual object (rename) | features and methods (ci) and objects (cs) of its controller; the controller name |
    | IO object, controller | features and methods of its controller; every tree object of the project (cs) |
    | script parameter | other parameters of the script and built-in or user features of the controller (cs) |

    The same user feature name may exist on two controllers, each a separate Lua state
    (confirmed in snapshot, op. 2026-11-30). The toolset is stricter in one place (design decision): script names are
    unique in the whole project, and every name it creates is compared without regard to case.
11. User features are plain Lua globals. A script global or function with the same name overwrites the feature.
    `setVar` uses a global named `t` internally, so never use a global `t`.
12. Write OML, never the generated forms. Raw `obj:get/set/execute/add_event(index)`, `setVar` and `getVar` in a
    script bypass OM's checks and depend on index numbers that change with the module interface: they are forbidden
    (`oml_lint` error; design decision, op. 2026-11-30). The only exception is an explicit order of the operator; the
    script then carries a header line `-- RAW-ALLOWED: op. YYYY-MM-DD <reason>`, `oml_lint` reports its raw forms as
    warnings, and every `omp.py build` of a package that contains it checks the indexes against the interfaces of the
    project's modules (`system-gm.json`): an index the object's interface lacks stops the build; a call on an object
    known only at run time gives a warning that names the script, the index and its meaning on every class the script
    names, so the operator can check it again after a module or firmware change. `omp.py raw <project>` runs the same
    check. `<controller>:execute(0, "<text>")`, the generator's remote-call form, is accepted.
13. When OM reads a configuration back from a controller, it maps only the forms its generator writes. This is
    about OM mapping configurations back, not a reason to write generated forms in a script (rule 12).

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
version, not from `system-gm.json`. That file is an export OM writes with every save: per object it lists the
features, methods and events of the object's interface with their indexes (confirmed in snapshot), so the toolset
reads indexes from it (`tools/interfaces.py`); it does not drive generation.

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
editor allows 4 commands per event (1 when edited from a Visual Builder component); neither the generator nor the
Send check counts them, and a real project held an event with 5 commands. The toolset writes at most 4 and
`omp.py check` warns about more (op. 2026-11-30): move such commands into a script. Put logic into a script and let
the event call it with literal arguments.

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

- `main.lua` (main CLU): `require "user"` and `require "om"` with garbage collection around them, the definition of
  `checkAlive()` (OM calls it to check the controller), `SYSTEM.Init()`, then an endless `SYSTEM.Loop()`. On a
  Gate-class controller (Gate, Wi-Fi device) `main.lua` has no loop and ends after `SYSTEM.Init()`. An application
  adds `dofile` and `init()` lines for its own file.
- One `<application>.lua` per application instance, if the project has any.
- `user.lua`: one function per script. No script runs when the file loads.
- `om.lua` (main CLU), in this order: firmware and hardware header; the storage object `STO99999`; `_type = {}`; the
  own controller and a proxy for every other controller (`OBJECT:new(1, ...)`); virtual objects; modules
  (`mm_<serial>`); IO objects with `-- NAME_IO <friendly>=<technical>` comments; user features as globals with
  `_type` entries; `toboolean`, `setVar`, `getVar`; event handlers with `add_event`; `function OnInit()` that sets
  the initial values of controller, module and virtual object features (a thermostat Source bound to a user feature
  is stored as Lua text, for example `getVar("tempLiving")`) and then runs the OnInit event commands (the start-up
  script); `add_event(0, OnInit)`; finally, at load time, `STO99999:execute(4, "<feature>")` for each persistent
  user feature (register it and restore its stored value) and `STO99999:execute(2, "<feature>")` for each other one
  (delete a stored value, so clearing "persist" drops the old value at the next start; method numbering from the
  firmware dump, unconfirmed on current firmware). The storage object and these lines are written only for a
  controller of hardware type 0x13 (CLU Z-Wave) with interface version 0x1FF or newer.
- `om.lua` on a Gate-class controller (Gate, Wi-Fi device): objects via `GATE:new` (HttpRequest 121, HttpListener
  120, Timer 6), no storage object, and the controller line with its network settings including the Wi-Fi password
  in clear text (empty when the project sets none). Treat such an `om.lua` as a secret.
- Inactive module: in the event part, a command that targets an object of an inactive module gets `--INACTIVE` and so
  does the `add_event` line of such an object's event (the handler function stays); `OnInit` sets no initial values
  for its objects; script lines are not changed (checked with the real generator). From OM code only: the module and
  IO declarations get `--INACTIVE`, and an inactive module none of whose objects is used anywhere is left out of
  `om.lua`. Send gives only a warning for an `if` line that names such an object. What a script line calling such an
  object does at run time (its global is `nil`) is unconfirmed. `tools/check_generated.py` reports every `--INACTIVE`
  line in the scripts and in `_events.lua`.
