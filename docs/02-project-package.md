# The Object Manager project package (.omp)

An `.omp` file is a zip archive with the whole project: the object model, every script, the device interface
definitions and diagnostic snapshots. Changes reach the controllers only through OM: the operator imports the package
and sends the configuration. This page describes the parts of the package, which ones you edit and how.

## Contents

| Entry | What it is | Edit? |
|---|---|---|
| `system.xml` | The project model: controllers, modules, IO, virtual objects, user features, scripts, event commands, object properties. XStream serialisation (see below). | Yes, only with `tools/omplib.py` operations or by the operator in OM. |
| `scripts/<controller>/<script>.lua` | Source of each script as written in OM (Lua with OML lines). The folder name is the controller's friendly name. | Yes: this is where code changes go. |
| `scripts/<controller>/<script>.lua.vd` | Serialised visual-builder diagram of the script. For hand-written scripts it is an empty diagram; OM uses the Lua text. | Copy an existing empty one for a new script; never edit. |
| `system-gm.json` | Export of the model with the full class definitions (methods with call type and index, features, events) of exactly the firmware versions in the project. Contains the project key. The generator does not read it. | Never. OM rewrites it on save. Read it for indexes. |
| `properties.xml` | Project settings including the project encryption key (`keyBytes`, `ivBytes`). | Never. Never print, copy or log its content. |
| `interfaces/`, `nodes/` | Device interface definitions and per-node data used by OM. | Never. |
| `diagnostics/<serial>/...` | Copies of `main.lua`, `om.lua`, `user.lua`, `CONFIG.JSON` and other files fetched from the controllers at earlier sends. | Never; read-only evidence of what ran on a controller. |
| `system_backup*.xml` | Older model copies kept by OM. | Never. |

The newest package the operator gives you is the source of truth. Do not pick an older unpacked copy because it is
already on disk. When the operator says they changed something in OM, ask for a fresh save (or a diagnostic pack)
before you build: building on an older package silently drops their change.

## How system.xml is built

`system.xml` is an XStream object stream:

- Every object is written in full once, as an element with `id="N"`, and referred to elsewhere as `reference="N"`.
  The first place an object appears holds its full definition, which can be deep inside another object (a controller's
  definition can sit inside the first IO element that refers to it).
- OM objects also carry a numeric `<id>` (object id). Both numberings must stay unique.
- The tree of the project is a hierarchy of `TreeObject` elements: `System` > `Object Manager` > one node per
  controller > folders and objects. Each controller node has one folder of type `SCRIPT_CONTAINER` with one
  `TreeObject` of type `SCRIPT` per script.
- A controller definition (`<clu id="N">`) holds `name`, `nameOnCLU` (technical name), `definedFeaturesList` (user
  features), `hardwareType`/`firmwareType` and the `scripts` list (`<Script reference="..."/>` per script). A script
  that is in the folder but not in this list is not sent.
- An object definition (for example a thermostat, `class="HardwarePeripheryCLU"`) holds `name`, `nameOnCLU`,
  `features` with one `EmbeddedFeature` per property (`name`, `initValue`), events with their commands
  (`<commands><string>CLU221000001-&gt;onInit()</string></commands>`) and methods.
- Text inside elements is XML-escaped: `->` is stored as `-&gt;`, quotes as `&quot;`.
- `isDirty` on a controller's tree node is the send flag: OM offers a controller for sending only when it is
  `true`. A project that OM saved after a send has every flag `false`; a package that changes only script texts and
  leaves the flags off makes OM report "the configuration on all controllers is current" and send nothing
  (confirmed on device, 2026-11-30). Every package must set the flag of each controller it changes.

Text edits must keep everything else byte for byte. Never re-serialise the file with a generic XML library: element
order, whitespace and references matter to OM.

## Supported edits

`tools/omplib.py` implements exactly these edits and checks them (tests in `tests/test_omplib.py`, verified against
the real OM generator on a production project):

| Edit | Function | What it writes |
|---|---|---|
| New script | `add_script(project, controller, name, source, params)` | `TreeObject` of type `SCRIPT` in the controller's script folder (new XStream ids and object id), `Script` reference in the controller's scripts list, `scripts/<controller>/<name>.lua` and a `.lua.vd` copied from the most common (empty) diagram of that controller. Parameters: name, type `NUMBER` or `STRING`, default. |
| New user feature | `add_feature(project, controller, name, type, default, persist)` | `DefinedFeature` in the controller's `definedFeaturesList` (expands an empty list). Types `NUMBER` and `STRING`. |
| Change a property | `set_property(project, object, property, old, new)` | The `initValue` of one `EmbeddedFeature` of one object; the old value must match exactly once. Example: a thermostat `Source` from `CLU221000001->panelTemp->Value` to `CLU221000001->tempLiving->Value`. |
| Change a script | copy the new source over `scripts/<controller>/<name>.lua` | Nothing in `system.xml`. |
| Send flag | `mark_dirty(project, controller)` | `isDirty` of the controller's tree node set to `true`. |
| Event commands | `set_event_commands(project, object, event, commands)` | The `<string>` commands of one event of one object or controller (for example `OnBusVoltageChange` of the controller; at most 4, the OM editor limit); an empty list removes them. |

Everything else is done by the operator in OM and you list it in the hand-over: new modules, IO objects, virtual
objects (timers, thermostats, presence, HTTP objects), deleting anything, renaming, BOOLEAN features.
Deleting a script by editing XML is forbidden; the operator deletes it in OM.

Names of new scripts, features and parameters must match `^[A-Za-z_][A-Za-z0-9_]*`, must not be reserved and must be
unique in the project; the functions refuse anything else.

## Building a new package

Never modify the input package and never overwrite an existing package. Every change becomes a new file
`projekt-<x.y.z>.omp` with the next version number: MINOR for new functions, PATCH for fixes, MAJOR only when the
operator orders it. The build is described by a manifest (JSON) kept with the change:

```json
{
  "base": "../projekt/projekt-2.2.0.omp",
  "output": "../projekt/projekt-2.3.0.omp",
  "version": "2.3.0",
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

`python3 -I tools/omp.py build <manifest> --om-home <OM dir>` then:

1. unpacks the base into a temporary directory;
2. applies features, new scripts, changed scripts, properties and event commands;
3. sets the send flag of every controller the manifest touches (scripts, features, the owner of every changed
   property) and checks that every `version_check` script contains `local PROJECT_VERSION = "<version>"`;
4. runs the static project check (below); any error stops the build;
   Every edit of `system.xml` reports the ranges it changes; a change of any other line stops the build with "edit
   changed system.xml outside the parts it reports";
5. compares the model before and after: nothing may be removed, and the added and changed items must be exactly the
   ones the manifest asks for ("nothing lost, nothing extra");
6. runs the real OM generator on every script and on the event handlers of every controller (an untranslatable line
   fails it) and checks the generated Lua with `luac -p`;
7. packs the result with the entry order and compression of the base, then reads the written package back and
   compares its model with the work directory.

`--no-transpile` skips step 6 and marks the package as a draft; a draft is never handed over.

## Static project check

`python3 -I tools/omp.py check <unpacked dir>` reports:

- errors: XML that does not parse, duplicate XStream ids, references to missing ids, duplicate object ids, a script
  node without its `.lua` file, a script node missing from its controller's scripts list, an event command or script
  line calling an unknown script (`Ctrl->name(`) or an unknown object (`Ctrl->obj->...`), every `oml_lint` error;
- warnings: a script file without a node (OM ignores it), a missing `.lua.vd`, every `oml_lint` warning.

## Comparing packages

`python3 -I tools/omp.py diff <old> <new>` (packages or unpacked directories) lists removed, added and changed items:
controllers, scripts and user features per controller (with type, default and persist), tree objects, files, file
contents, object property values and event command blocks. Exit code 1 when anything was removed. Run it on every
package you hand over and on every package the operator sends back, to see what they changed in OM.

## Diagnostic pack

OM can export a diagnostic pack (zip): for each controller `CONFIG.JSON` (firmware version, every TF-Bus and Z-Wave
device with its status), `config.txt`, `main.lua`, `om.lua`, `user.lua`, `debug.bin` (empty when the controller has no
crash record), plus the OM log, the project zip and an automatic project backup. Use it to:

- prove what really runs: compare each function of the controller's `user.lua` with the Lua the generator produces
  from the package (`tools/om_generate.py`, then `tools/compare_user_lua.py`);
- read firmware versions and device status;
- get the operator's current project state (the backup `.omp` in the pack).

The pack contains the project key and device certificates' metadata; keep it out of git and never quote its secrets.
