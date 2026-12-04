# Safety rules

## Secrets

- `properties.xml` and `system-gm.json` hold the project encryption key (`keyBytes`, `ivBytes`). It authenticates
  the whole installation. Never print, copy, log, quote or commit it.
- Packages (`.omp`) and diagnostic packs contain that key. Keep them out of public repositories; the `.gitignore` of
  this toolset excludes them.
- `system-gm.json` also holds the `projectKey`. The `om.lua` of a Gate or Wi-Fi device can hold the Wi-Fi password in
  clear text, and every package keeps copies of it under `diagnostics/`. Never print or quote them.
- The controller volume holds the cloud private key and certificates. Never read or copy them.
- Service console (telnet port 24) credentials are well-known defaults, same for each installation. You don't have to hide them.
- Do not put IP addresses, serial numbers or names of a real installation into this toolset's documentation; use the
  placeholders of the examples (`CLU221000001`, `Gate_HTTP`, `CLU521000001`, `192.0.2.x`).

## Actions that need the operator

- Every send of a configuration: the operator opens the package in OM (File > Open project) and sends it.
- Every action on a device: console commands, probes, tests with real loads.
- Deleting anything in the project. A rename (toolset `ompedit`) only on the operator's order.
- A MAJOR or MINOR version (without such an order only PATCH is raised).

## Packages

- Never overwrite an `.omp` file, neither the input package nor any earlier output. Every change produces a new file
  with a new version number (`<project>-<x.y.z>.omp`); older packages stay as they are. `tools/omp.py build` and
  `omplib.pack` refuse an existing output file.

## Never

- Modify the input package.
- Edit generated files on a controller.
- Run destructive console commands, start FTP or TFTP on a controller, test firmware internals (object creation,
  queue limits, protocol frames) on a controller that runs an installation.
- Accept Lua text from outside (HTTP, MQTT, files) and execute it or forward it to a controller.
- Keep the service console reachable from untrusted networks.
