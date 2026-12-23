---
name: install-lean
title: Install Lean and set up a project
description: Use before Lean work when no Lean 4 toolchain or workspace project is ready yet, or when connecting to an existing Lean project, to find lean/lake/elan, ask consent before installing elan or downloading the Mathlib cache, and set up the project.
keywords:
- lean
- lean4
- elan
- lake
- mathlib
- install
- level:L2
---

# Install Lean and set up a project

Use this skill when a Lean connector tool reports that `lake` or the Lean language server could not start, when setting up a workspace's first Lean project, or when connecting to an existing Lean project on this computer.

## 0. Check the machine and project first

The Lean connector (`lean-lsp-mcp`) starts and exposes its tools even when Lean is not installed yet; before a project exists it reports `"No valid Lean project path found"`, and when a project exists without `lake` it reports that it could not launch `lake`.

Check only the standard toolchain locations and the target project before installing anything (avoid crawling unrelated parent directories, which can time out or pick up unrelated folders):

- Look for `elan`, `lean`, and `lake` on `PATH`, in `$ELAN_HOME/bin` when `ELAN_HOME` is set, and in `~/.elan/bin` (`%USERPROFILE%\.elan\bin` on Windows).
- Check whether `<workspace>/lean/` (with `lean-toolchain`, a lakefile, and `.lake/build`) or a configured `lean_project` is already built; when both `lake` and the built project are already there (for instance in a later conversation), setup is already done and nothing needs to be installed or fetched again.
- Also check whether `rg` (`ripgrep`) is on `PATH`, since `lean_local_search` relies on it for fast local declaration search.

**Existing Lean project.** If the person already has or names an existing Lean project folder (a folder containing `lean-toolchain` and either `lakefile.toml` or `lakefile.lean`), load `set_connector_value` with `search_tools` if needed and point the Lean connector's **Lean project folder** (`lean_project`) at it:

```text
set_connector_value(connector="lean", key="lean_project", value="<folder>")
```

An existing project's own `lean-toolchain` and lakefile govern its build: `elan` automatically downloads and selects that exact Lean version the first time `lake` runs there. Leave the project's toolchain and configuration files as they are rather than initializing a new project inside it. If the project folder sits outside the current workspace, pass `access_paths` on `shell_bash` when shell commands need to reach it so CLIO asks the person to grant folder access (which also widens the connector server's sandbox territory).

## 1. Ask before installing

When `elan`, `lean`, or `lake` is not found in those locations, installing is the person's decision: call `ask_user` right away and wait on its returned `Question` handle with `wait_tasks` so the person gets a choice card and the turn continues as soon as they answer (stopping with a plain-text offer leaves no card to answer and drops the proof mid-request). Offer clear choices:

- **Install Lean now**
- **I'll install it myself**
- **Leave it for now**

Include two concrete facts in the question so consent is informed:

1. `elan` (the Lean version manager) is installed for the person's user account (`$ELAN_HOME` when set, otherwise `~/.elan`), requiring no administrator rights.
2. Initializing a new Mathlib project downloads Mathlib's prebuilt `.olean` cache (hundreds of megabytes over the network, unpacking to roughly 1–2 GB on disk) so Mathlib does not have to be compiled from source.

If the person declines or prefers to install Lean themselves, install nothing, state clearly that Lean kernel checking did not run, and continue with any non-Lean work that is still useful.

## 2. Install `elan`

Install `elan` per user, non-interactively, with no default toolchain so each project's `lean-toolchain` file chooses its exact Lean release. One user-account install serves every later conversation.

- **Linux and macOS:**

  ```sh
  curl https://elan.lean-lang.org/elan-init.sh -sSf | sh -s -- -y --default-toolchain none
  ```

  Add `--no-modify-path` when `ELAN_HOME` is set to a custom location so shell profiles stay untouched. If `~/.elan/bin` was not on CLIO's startup `PATH` and `~/.local/bin` is on `PATH`, symlinking `elan`, `lean`, and `lake` into `~/.local/bin` lets the already-running Lean MCP server find `lake` right away without a restart.

- **Windows (PowerShell):**

  Download `https://elan.lean-lang.org/elan-init.ps1` to a scratch file and run it non-interactively:

  ```powershell
  Invoke-WebRequest https://elan.lean-lang.org/elan-init.ps1 -OutFile $installer
  & $installer -NoPrompt 1 -DefaultToolchain none
  ```

  Add `-NoModifyPath 1` when `$env:ELAN_HOME` is set so the user registry `PATH` is not modified. Prepend `elan`'s `bin` folder (`"$env:ELAN_HOME\bin"` when set, else `"$env:USERPROFILE\.elan\bin"`) to `$env:PATH` in setup shell calls if the shell has not picked it up yet.

**Sandbox folder access.** `elan` belongs in `$ELAN_HOME` (or `~/.elan`) rather than session scratch because session scratch belongs to one conversation, whereas `$ELAN_HOME` / `~/.elan` serves every conversation without reinstalling. Because that folder sits outside the session's initial write list, pass `access_paths` naming `$ELAN_HOME` (or `~/.elan`) directly on the `shell_bash` call that installs `elan` (and when `lake` later downloads a new toolchain there); Mathlib's cache tool already uses `$MATHLIB_CACHE_DIR` or `$XDG_CACHE_HOME/mathlib`, which CLIO routes into its writable cache folder.

## 3. Create the workspace `lean/` project

When no existing Lean project is being used and `<workspace>/lean/` does not exist yet, create the Mathlib project at `<workspace>/lean/` (not in session scratch or `TMP`, so every conversation in the workspace reuses the built `.lake` packages without re-fetching and `lean-lsp-mcp` finds `<workspace>/lean/` automatically):

1. Create `<workspace>/lean/`, seed `lean-toolchain` from Mathlib's current toolchain so `elan` fetches that exact Lean version without needing a global default, and initialize a Mathlib package named `Proofs` inside `lean/` (`lean` itself is reserved by Lake for Lean's compiler library `import Lean`, so initializing `Proofs` inside `lean/` keeps the folder at `<workspace>/lean/` while giving your modules the `Proofs` namespace):

   ```sh
   mkdir -p lean && cd lean
   curl -fsSL https://raw.githubusercontent.com/leanprover-community/mathlib4/master/lean-toolchain -o lean-toolchain
   lake init Proofs math
   ```

   On Windows PowerShell:

   ```powershell
   New-Item -ItemType Directory -Force lean | Out-Null
   Set-Location lean
   Invoke-WebRequest https://raw.githubusercontent.com/leanprover-community/mathlib4/master/lean-toolchain -OutFile lean-toolchain
   lake init Proofs math
   ```

2. Inside `<workspace>/lean/`, run `lake update`, `lake exe cache get`, and `lake build` as a **background shell task** (`shell_bash` in background mode). Tell the person that fetching Mathlib and its prebuilt `.olean` cache takes a few minutes on the first setup, and wait on the background task (`wait_tasks`). `lake update` resolves `lake-manifest.json` and clones Mathlib's package metadata, and running `lake exe cache get` before `lake build` ensures prebuilt `.olean` files are unpacked so Mathlib is not compiled locally (building Mathlib from source takes hours and heavy memory).

3. With `lean_project` left empty, `lean-lsp-mcp` detects `<workspace>/lean/` from any file path inside it; you can also pin it for this conversation with `set_connector_value(connector="lean", key="lean_project", value="<workspace>/lean")`.

## 4. Optional domain libraries

Mathlib alone is the default setup so projects stay lean and fast to initialize. When a problem genuinely requires definitions or theorems from another Lean 4 package (for example **Physlib** for physics formalizations), explain which package is needed and ask the person before adding the dependency to `lakefile.toml` or `lakefile.lean` and running `lake update`, `lake exe cache get`, and `lake build`, because extra dependencies pull additional repositories and may compile uncached modules locally.
