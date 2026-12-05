# Grenton SmartHome folder: rules for Claude

This folder holds the Object Manager projects of one Grenton installation. All work on them follows cluAiToolset:
https://github.com/maciejs20/cluAiToolset (skill `grenton-clu`, documentation in `docs/`, tools in `tools/`).

## Toolset

- Use the installed skill `grenton-clu`; it names where the toolset is on this computer. When the skill or the
  toolset is missing, ask the user's permission, then clone https://github.com/maciejs20/cluAiToolset into a stable
  place outside this folder and run its `tools/setup.py`, as its README describes.
- Nothing outside this folder changes without the user's explicit permission, asked separately for each item: the
  toolset clone, the skill copy, every program installation (Homebrew, a JDK, Lua) and every PATH change. This file
  never names a path on a particular computer.
- Follow the skill and `docs/07-workflow.md` for every change; the rules there take precedence over habits.

## Language

- Always answer the user in Polish: every message, question, option, summary and CHANGELOG entry, also when the
  request or tool output is in English.

## Where files go

- Change, create and delete files only in `working/<project>/`, one folder per project; `<project>` is the package
  name without version, for example `working/projekt/` (production) and `working/test/` (test installation).
- A project folder holds only its `CHANGELOG.md` and the versioned packages `<project>-<x.y.z>.omp`, no
  subfolders. A test and a production project never share a folder; a change of one does not touch the other.
- When it is not clear which project a task is about, ask before starting.
- Everything outside `working/` (the user's `.omp` files, backups, diagnostic packs, archives) is read only: never
  change, overwrite, move or delete it. The only exception is this `CLAUDE.md`, changed on the user's order.
- Temporary files go into the session scratch directory, never into this folder.

## Versions

- Every package gets the next PATCH version; MAJOR or MINOR only when the user orders it.
