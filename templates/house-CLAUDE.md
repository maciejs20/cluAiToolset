# Grenton SmartHome folder: rules for Claude

This folder holds the Object Manager projects of one Grenton installation. All work on them follows cluAiToolset:
https://github.com/maciejs20/cluAiToolset (skill `grenton-clu`, documentation in `docs/`, tools in `tools/`).

## Toolset

- Use the installed skill `grenton-clu`. The toolset is `cluAiToolset/` in this folder; when it is missing, clone
  https://github.com/maciejs20/cluAiToolset there (no question needed, it is inside this folder) and run
  `tools/setup.py --check`, as its README describes; the full `tools/setup.py` (it writes the global skill copy)
  only after the user agrees.
- `cluAiToolset/` is the toolset: change it only by updating it (`git pull`, then `setup.py`), by the Lua download
  into its `.local/` and by its git-ignored work files (`work/`: unpacked packages, script sources and generated Lua of
  the current change, deleted after the hand-over). Project work writes only into `working/<project>/`; everything else stays read
  only. This file never names a path on a particular computer.
- Ask the user first, separately for each item, before the global skill copy in `~/.claude/skills`, any system-wide
  install (a JDK, Homebrew formulas, a package manager; the user installs Homebrew itself) and any connection to a controller. Never change PATH or a shell
  profile.
- Follow the skill and `docs/07-workflow.md` for every change; the rules there take precedence over habits.

## Language

- Always answer the user in Polish: every message, question, option, summary and CHANGELOG entry, also when the
  request or tool output is in English.

## Where files go

- Create and change project files (packages, `CHANGELOG.md`) only in `working/<project>/`, one folder per project; `<project>` is the package
  name without version, for example `working/projekt/` (production) and `working/test/` (test installation).
- A project folder holds only its `CHANGELOG.md` and the versioned packages `<project>-<x.y.z>.omp`, no
  subfolders. A test and a production project never share a folder; a change of one does not touch the other.
- When it is not clear which project a task is about, ask before starting.
- Everything outside `working/` (the user's `.omp` files, backups, diagnostic packs, archives, `cluAiToolset/`) is
  read only: never change, overwrite, move or delete it. The exceptions are this `CLAUDE.md`, changed on the user's
  order, and `cluAiToolset/`, changed only as described under Toolset.
- Work files go into `cluAiToolset/work/<project>-<x.y.z>/`, never into `working/` and never into the system
  temporary directory; delete them after the hand-over.

## Versions

- Every package gets the next PATCH version; MAJOR or MINOR only when the user orders it.
