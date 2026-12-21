# The Object Manager project package (.omp)

An `.omp` file is a zip archive with the whole project: the object model, every script, the device interface
definitions and diagnostic snapshots. Changes reach the controllers only through OM: the operator opens the package
(File > Open project) and sends the configuration ("Send all", Polish "Wyślij wszystko"). This page describes the parts
of the package, which ones you edit and how.

## Contents

| Entry | What it is | Edit? |
|---|---|---|
| `system.xml` | The project model: controllers, modules, IO, virtual objects, user features, scripts, event commands, object properties. XStream serialisation (see below). | Yes, only with `tools/omplib.py` operations or by the operator in OM. |
| `scripts/<controller>/<script>.lua` | Source of each script as written in OM (Lua with OML lines). The folder name is the controller's friendly name. | Yes: this is where code changes go. |
| `scripts/<controller>/<script>.lua.vd` | Serialised visual-builder diagram of the script. For hand-written scripts it is usually an empty diagram and may hold an old one; OM ignores it while the script is marked as edited by hand (`isManualEdit`) and uses the Lua text (from OM code, confirmed in snapshot). | Copy an existing empty one for a new script; never edit. |
| `system-gm.json` | Export of the model with the full class definitions (methods with call type and index, features, events) of exactly the firmware versions in the project. Contains the project key. The generator does not read it. | Never. OM rewrites it on save. Read it for indexes (`tools/interfaces.py` returns the interfaces without the key). |
| `properties.xml` | Project settings including the project encryption key (`keyBytes`, `ivBytes`). | Never. Never print, copy or log its content. |
| `interfaces/`, `nodes/` | `interfaces/` is usually empty: OM takes device interfaces from its installation. `nodes/` holds per-node `data.json` files (confirmed in snapshot). | Never. |
| `diagnostics/<serial>/<file>/<timestamp>_<W or R>_<file>` | Copies of `main.lua`, `om.lua`, `user.lua`, `config.json`, `cloud-public.crt` and other files written to or read from the controllers at earlier sends (confirmed in snapshot). A Gate's `om.lua` holds the Wi-Fi password. | Never; read-only evidence of what ran on a controller. Never print or quote a Gate `om.lua`. |
| `system_backup*.xml` | Older model copies kept by OM. | Never. |

The newest package the operator gives you is the source of truth. Do not pick an older unpacked copy because it is
already on disk. When the operator says they changed something in OM, ask for a fresh save (or a diagnostic pack)
before you build: building on an older package silently drops their change.

## How system.xml is built

`system.xml` is an XStream object stream:

- Every object is written in full once, as an element with `id="N"`, and referred to elsewhere as `reference="N"`.
  The first place an object appears holds its full definition, which can be deep inside another object (a controller's
  definition can sit inside the first IO element that refers to it).
- Which object carries a controller's definition depends on where OM first writes it. On a main CLU and on a Wi-Fi
  device it was a module IO, with the controller nested in its module. On Gates it was a peripheral object of the
  Gate itself: an HTTP request (`ProgrammablePeripheryCLU`) on a Gate HTTP, a Modbus object on a Gate Modbus and the
  Satel module (`HardwarePeripheryCLU`) on a Gate Alarm, with the full `<clu id="N">` between the object's element
  head and its `<name>` (confirmed in snapshot, op. 2026-12-21). Deleting such an object in OM removes the controller
  definition with it (unconfirmed).
- OM objects also carry a numeric `<id>` (object id). Both numberings must stay unique.
- The tree of the project is a hierarchy of `TreeObject` elements: `System` > `Object Manager` > one node per
  controller > folders and objects. Each controller node has one folder of type `SCRIPT_CONTAINER` with one
  `TreeObject` of type `SCRIPT` per script.
- A controller definition (`<clu id="N">`) holds `name`, `nameOnCLU` (technical name), `definedFeaturesList` (user
  features), `firmwareVersion` (interface version), `hardwareType`/`firmwareType` and the `scripts` list
  (`<Script reference="..."/>` per script). OM rebuilds each controller's scripts list from its script folder when it
  opens the project, so a script node missing from the list is added then (from OM code); the toolset still writes
  both and `omp.py check` warns about a missing list entry. A `.lua` file without a node in the script folder is never
  read (from OM code).
- An object definition (for example a thermostat, `class="HardwarePeripheryCLU"`) holds `name`, `nameOnCLU`,
  `features` with one `EmbeddedFeature` per property (`name`, `initValue`), events with their commands
  (`<commands><string>CLU221000001-&gt;onInit()</string></commands>`) and methods.
- Text inside elements is XML-escaped: `->` is stored as `-&gt;`, quotes as `&quot;`.
- `isDirty` on a controller's tree node is the send flag: "Send all" sends exactly the controllers whose flag is
  `true`. A project that OM saved after a send has every flag `false`; with all flags off "Send all" reports that the
  configuration on all controllers is up to date and only offers to resend every controller. Sending a single
  controller from its menu has no such check (from OM code; seen by the operator, op. 2026-11-30). Every package must
  set the flag of each controller it changes.

Text edits must keep everything else byte for byte. Never re-serialise the file with a generic XML library: element
order, whitespace and references matter to OM.

## Supported edits

`tools/omplib.py` implements exactly these edits and checks them (tests in `tests/test_omplib.py`, verified against
the real OM generator on a production project):

| Edit | Function | What it writes |
|---|---|---|
| New script | `add_script(project, controller, name, source, params)` | `TreeObject` of type `SCRIPT` in the controller's script folder (new XStream ids and object id), `Script` reference in the controller's scripts list, `scripts/<controller>/<name>.lua` and a `.lua.vd` copied from the most common (empty) diagram of that controller. Parameters: name, type `NUMBER` or `STRING`, default. |
| New user feature | `add_feature(project, controller, name, type, default, persist)` | `DefinedFeature` in the controller's `definedFeaturesList` (expands an empty list). Types `NUMBER`, `STRING`, `BOOLEAN`, `OTHER` with OM's initial value rules; `persist` only where OM offers it ([01-platform.md](01-platform.md#persistence)). `BOOLEAN` and `OTHER` are written like the other types but no package with them has been opened in OM yet (unconfirmed): with the first such feature, ask the operator to open the package in OM and check the feature before sending (op. 2026-11-30). |
| Change a property | `set_property(project, object, property, old, new)` | The `initValue` of one `EmbeddedFeature` of one object; the old value must match exactly once. Example: a thermostat `Source` from `CLU221000001->panelTemp->Value` to `CLU221000001->tempLiving->Value`. |
| Change a script | copy the new source over `scripts/<controller>/<name>.lua` | Nothing in `system.xml`. |
| Send flag | `mark_dirty(project, controller)` | `isDirty` of the controller's tree node set to `true`. |
| Event commands | `set_event_commands(project, object, event, commands)` | The `<string>` commands of one event of one object or controller (for example `OnBusVoltageChange` of the controller; at most 4, the OM editor limit, op. 2026-11-30); an empty list removes them. |
| Rename a controller | `ompedit.rename_controller(project, old, new, convert_visual)` | The name of the controller definition and tree node, the folder `scripts/<old>` moved to `scripts/<new>`, and every `<old>->` changed to `<new>->` where the character before it is not a letter or digit: in the Lua text of every script, in every event command and in the initial values of TABLE features (such as a thermostat `Source`). These are the places and the rule of OM's own rename (from OM code). The technical name (`nameOnCLU`) stays. |
| Rename an object | `ompedit.rename_object(project, old, new, convert_visual)` | The name of a module IO or virtual object (definition and tree node) and every `<controller>-><old>->` in the same places as a controller rename (from OM code). |
| Rename a script | `ompedit.rename_script(project, controller, old, new, convert_visual)` | The name of the script's tree node and `Script` definition and every `<controller>-><old>(` changed to `<controller>-><new>(` by the same rule in the Lua text of every script and in every event command; TABLE values are not changed (from OM code). The files `scripts/<controller>/<old>.lua` and `.lua.vd` are renamed to `<new>` (design decision: OM writes the files under the new name when it saves and deletes no old file, from OM code). The new name follows the rules of a new script; a change of case only is allowed, as in OM. |
| Rename a user feature | `ompedit.rename_feature(project, controller, old, new, convert_visual)` | The name of the `DefinedFeature` and every `<controller>-><old>` changed to `<controller>-><new>` by the same rule in the Lua text of every script, in every event command and in TABLE values, plus every myGrenton interface entry that names the feature (`"index": "<old>"` with the controller's technical name as `"objectName"` in `nodes/*/*.json`, line ends kept). OM has no such rename (see below); the rule and the interface change are a design decision. The new name follows the rules of a new user feature; a change of case only is allowed. Not yet opened in the OM GUI or sent to a controller (unconfirmed, op. 2026-12-21). |
| New timer | `ompedit.add_timer(project, controller, name, time_ms, mode)` | A copy of an existing timer definition of a controller with the same hardware type and interface version (the project must hold one): new XStream ids, the target controller, no event commands, `Time` and `Mode` (0 CountDown, 1 Interval), `existsOnCLU` false and a technical name `TIM` + 4 random digits unused in the project, as OM names a new object (from OM code); a tree node of type `HARDWARE_PERIPHERY` below the controller node. Loaded and generated by the real OM 1.14.0 generator; not yet opened in the OM GUI or sent to a controller (unconfirmed, op. 2026-12-04). |

A rename leaves no reference behind: when the old name is still referred to anywhere else in `system.xml` after the
edit, the rename is refused. A script rename is also refused when `<controller>-><old>` appears anywhere without `(`
right after it, since OM changes only calls, and when a script of the same controller uses `<old>` as plain Lua code
outside comments and strings (a direct call `<old>()` or the function passed as an event handler), because the
generated global function gets the new name (design decision; OM checks neither). A visual script (`isManualEdit`
false) gets its Lua text from its diagram, which the toolset cannot change; a rename that touches one is refused
unless `convert_visual` is set, which marks the script as edited by hand and changes its text (OM then keeps the old
diagram and uses the text). Visual Builder pages and myGrenton interfaces are not changed by a rename, while OM
changes them (from OM code): check that the project has none that use the renamed name. `system-gm.json` is not
changed (never edited); until OM saves the project again, a renamed controller is found in it by its technical name,
which a rename keeps.

OM has these renames (from OM code): controller, script, virtual object, module IO object, tree folder (a node of
type `CONTAINER` holding links to objects) and a module moved to another controller. The toolset does the first
four. For a module IO object OM also changes `<folder>-><old>->` for every tree folder; the toolset refuses an object
rename when such a reference exists. Renaming a tree folder is left to OM (op. 2026-12-04): renamed in the tree, OM
replaces the bare `<old folder>` everywhere (scripts, event commands, TABLE values) by the same preceding-character
rule; renamed in the folder's dialog, it changes `<old folder>-><object>->` for each object in the folder (from OM
code). Moving a module, which OM does when it finds the module on the bus of another controller and changes
`<old controller>-><object>->` of each of its objects, is left to OM too. OM has no rename of a user feature: its editor
replaces the list of user features and changes no reference (from OM code). The toolset renames one with
`rename_feature` (design decision, op. 2026-12-21). It refuses the rename when `<controller>-><old>` is the start of a
longer name (also in a comment), when `<old>` is used in code other than through `<controller>-><old>` (a
`getVar("<old>")` call, any string or long string; `<other controller>-><old>` is another feature and is left alone),
and when an interface file names `<old>` in any other way than as a user feature of that controller, or cannot be
read. In comments a bare `<old>` stays and `<controller>-><old>` changes like code.

An object that carries its controller's definition between its element head and its `<name>` (see "How system.xml is
built") is not found by the toolset: `omp.py build` stops with `object <name> not found`, `rename_object` and
`set_event_commands` with `0 definitions found` and `set_property` with `0 matches` (toolset behaviour, checked on a
real project, op. 2026-12-21). Only OM changes such an object. To keep every object in use changeable by the toolset
(design decision, op. 2026-12-21), the operator, in OM: renames the carrying object to a placeholder whose name says
what it holds (for example `Gate_HTTP_Controller_Placeholder`; one per controller, names are unique), creates a new
object of the same type and settings under the name the project uses, and the package after that save points the
scripts and event commands at the new object (OM's rename changes every reference to the placeholder name, from OM
code). The placeholder is never used, edited or deleted; a Modbus placeholder gets `RefreshInterval` 0 (design
decision). A Satel module is not replaced this way (design decision, op. 2026-12-21): it holds the alarm panel's
address and keys, and it stays the one object of its Gate that only OM changes.

Everything else is done by the operator in OM and you list it in the hand-over: new modules, IO objects, virtual
objects other than timers (thermostats, presence, HTTP objects), deleting anything.
Deleting a script by editing XML is forbidden; the operator deletes it in OM.

Names of new scripts, features and parameters must match `^[A-Za-z_][A-Za-z0-9_]*` and must not be reserved; a
feature name has at most 100 characters. A new script name must be unique in the project (design decision, stricter
than OM, which checks only the script's own controller) and must not be a feature or method of its controller. A new
user feature name must not be a user or built-in feature or a script parameter of its controller, nor the name of an
object, script or controller anywhere; the same feature name on another controller is allowed, as in OM (confirmed
in snapshot, op. 2026-11-30). A parameter name must be unique in its script and not a feature of the controller.
Names are compared without regard to case except parameters, which OM compares case-sensitively; the functions
refuse anything else. The OM rules per kind of name are in
[03-oml-generator.md](03-oml-generator.md#rules-for-script-sources).

## Building a new package

Never modify the input package and never overwrite an existing package. Every change becomes a new file
`<project>-<x.y.z>.omp` with the next version number. MAJOR and MINOR change only when the operator orders it;
otherwise every package, new functions included, raises only PATCH (design decision, op. 2026-12-04). The build is
described by a manifest (JSON) kept with the change:

```json
{
  "base": "<house folder>/working/projekt/projekt-2.2.0.omp",
  "output": "<house folder>/working/projekt/projekt-2.2.1.omp",
  "version": "2.2.1",
  "features": [
    {"controller": "CLU221000001", "name": "tempLiving", "type": "NUMBER", "default": "0", "persist": false}
  ],
  "scripts": [
    {"controller": "CLU221000001", "name": "calcTempLiving", "source": "CLU221000001/calcTempLiving.lua",
     "new": true},
    {"controller": "CLU221000001", "name": "onTimer5min", "source": "CLU221000001/onTimer5min.lua"}
  ],
  "properties": [
    {"object": "thermo_living", "property": "Source",
     "old": "CLU221000001->panelTemp->Value", "new": "CLU221000001->tempLiving->Value"}
  ],
  "events": [
    {"object": "window_living", "event": "OnSwitchOn", "commands": ["CLU221000001->calcWindows(\"living\", 1)"]}
  ],
  "version_check": [{"controller": "CLU221000001", "script": "onInit"}]
}
```

A new script entry may carry `"params"`: a list of `{"name", "type" (NUMBER or STRING, default NUMBER),
"default"}` in call order. An omitted `"default"` becomes `0` (NUMBER) or `default` (STRING); only an explicit
`""` gives no `if p == nil` block in the generated function (from OM code, see
[03-oml-generator.md](03-oml-generator.md)).

Optional keys: `"renames"` (list of `{"kind": "controller" | "object" | "script" | "feature", "old", "new"}`, a
script or user feature rename also with `"controller"`, its name at that point; applied first and in order; the
other entries use the new names), `"timers"` (list of `{"controller", "name", "time_ms", "mode"}`, applied after
the renames) and `"convert_visual": true` (see above). The diff check applies the renames to the base model first, so
a renamed item is not reported as removed; `omp.py diff <old> <new> --manifest <manifest>` does the same. The send
flag is set on every renamed controller, on the controller of every renamed object, script or user feature and of
every new timer and on every controller whose scripts, event commands or TABLE values a rename changed; the package
keeps the entry order with the moved script folders and renamed script files.

`python3 -I tools/omp.py build <manifest> --om-home <OM dir>` then:

1. unpacks the base into a temporary directory;
2. applies features, new scripts, changed scripts, properties and event commands;
3. sets the send flag of every controller the manifest touches (scripts, features, the owner of every changed property
   and of every changed event command) and checks that every `version_check` script contains `local PROJECT_VERSION =
   "<version>"`;
4. runs the static project check (below); any error stops the build; then checks the indexes of every script with a
   `-- RAW-ALLOWED:` header line against the interfaces in `system-gm.json` (`tools/rawcheck.py`, printed as
   `raw index: scripts=<n> resolved=<n> dynamic=<n> errors=<n>`): an index missing from the object's interface stops
   the build, a call on an object known only at run time is a warning that names the script, the index and its
   meaning on each class the script names. Every edit of `system.xml` reports the ranges it changes; a change of any
   other line stops the build with "edit changed system.xml outside the parts it reports";
5. compares the model before and after: nothing may be removed, and the added and changed items must be exactly the
   ones the manifest asks for ("nothing lost, nothing extra");
6. runs the real OM generator on every script and on the event handlers of every controller (an untranslatable line
   fails it) and checks the generated Lua with `luac -p`;
7. packs the result with the entry order and compression of the base, then reads the written package back and
   compares its model with the work directory.

`--keep-work <dir>` keeps the work directory and, after a successful build with `--om-home`, also writes the generated
Lua of every controller (the output of step 6) to `<dir>/generated/<controller>/<script>.lua`, so a reviewer needs no
second generator run. The `generated` directory is not part of the package.

`--no-transpile` skips step 6 and marks the package as a draft: its name ends in `-draft.omp` and the last line is
`build: DRAFT <file>` instead of `build: OK <file>`. A draft is never handed over.

## Static project check

`python3 -I tools/omp.py check <unpacked dir>` reports:

- errors: XML that does not parse, duplicate XStream ids, references to missing ids, duplicate object ids, a script
  node without its `.lua` file, an event command or script line calling an unknown script (`Ctrl->name(`) or an
  unknown object (`Ctrl->obj->...`), every `oml_lint` error;
- warnings: a script file without a node (OM ignores it), a script node missing from its controller's scripts list
  (OM adds it when it opens the project), a missing `.lua.vd`, an event with more than 4 commands (move them into a
  script), every `oml_lint` warning.

`python3 -I tools/omp.py raw <dir|package>` runs only the index check of the RAW-ALLOWED scripts and also prints the
resolved calls with the name each index has.

In `omp.py build` the `oml_lint` errors of scripts the change does not touch are warnings: existing scripts must not
block a build.

## Controller identity

`python3 -I tools/omp.py controllers <dir|package>` prints `controller: <name> serial=<n> ip=<address>
persist=yes|no` per controller; `omp.py build` prints the same lines. `persist=yes` means OM offers "persist" for a
user feature of that controller (`omplib.persistence_supported`, [01-platform.md](01-platform.md#persistence)).
`system.xml` stores the serial number in hex (`<serialNumber>`), CLU discovery in Object Manager shows it in decimal;
the tool prints the decimal form (confirmed on device). The lines go into the hand-over, so the operator can tell that
OM has the right project open (`07-workflow.md`, step 8).

## Modules and references

`python3 -I tools/omp.py modules <dir|package> [<controller>]` prints one `module:` line per `<module>` entry of the
model (serial = `moduleID`, class, firmware = `moduleTypeFirmware`.`moduleVersion`, `active`, IO counts by type) and
one indented line per IO object that holds it. One `moduleID` can appear as two entries with different classes; each
is printed. Objects without a module (virtual objects) are not listed (confirmed in snapshot).

`python3 -I tools/omp.py refs <dir|package> <object>` prints every place that uses the object as a whole OML name
(`O1` does not match `O10`): script lines, the object's own event commands, event commands of other objects and
embedded feature values such as a thermostat `Source`; exit 1 when the object does not exist. Run it before
changing, renaming or disconnecting an object (from OM code, design decision).

## Comparing packages

`python3 -I tools/omp.py diff <old> <new>` (packages or unpacked directories) lists removed, added and changed items:
controllers, scripts and user features per controller (with type, default and persist), tree objects, files, file
contents, object property values and event command blocks. Exit code 1 when anything was removed. Run it on every
package you hand over and on every package the operator sends back, to see what they changed in OM.

## Diagnostic pack

OM can export a diagnostic pack (zip): for each controller `CONFIG.JSON` (firmware version, every TF-Bus and Z-Wave
device with its status), `config.txt`, `main.lua`, `om.lua`, `user.lua`, `debug.bin` (often empty; whether empty means
no crash record is unconfirmed), plus the OM log, the project zip and an automatic project backup. Use it to:

- prove what really runs: compare each function of the controller's `user.lua` with the scripts the generator
  produces from the package, and the event handlers (`_events.lua`) with its `om.lua` (`tools/om_generate.py`, then
  `tools/compare_user_lua.py --om <om.lua> <user.lua> <generated>/<controller>`);
- compare models: `omp.py diff` takes the backup `.omp` inside the pack (unzip the pack first), not the pack itself;
- read firmware versions and device status;
- get the operator's current project state (the backup `.omp` in the pack).

The pack contains the project key and device certificates' metadata; keep it out of git and never quote its secrets.
