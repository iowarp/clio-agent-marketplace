---
name: use-marimo
title: Use a marimo notebook
description: Use to open a marimo notebook with the person, either for pairing (cells and code, edited together in its live kernel through marimo-pair) or as an app (code hidden, controls and results to read and operate) - start its server, show it in the shared browser, and read what it shows.
keywords:
- marimo
- notebook
- reactive notebook
- python notebook
- notebook app
- app mode
---

# Use a marimo notebook

marimo notebooks are Python files whose cells rerun when what they depend on changes. A
running notebook has a server, a kernel for each open notebook page, and the page the
person reads. The same `.py` file opens two ways.

## Two ways to open one notebook

- **Pairing** (`marimo edit`) shows the cells and their code. It fits building and
  exploring with the person: both of you see and change the same running notebook, and
  marimo's own agent interface works in its kernel. The `marimo-pair` skill in this
  plugin documents that interface and carries its scripts.
- **As an app** (`marimo run`) hides the code and shows only what the cells display:
  controls, charts and text. It fits a result the person will read and operate, when
  they asked for an app, a dashboard or something to explore, not for a notebook to
  work in. `build-marimo-app` covers laying a notebook out so it reads well this way,
  and exporting the app as a web page to host or send, which runs without CLIO.

Both open the one file; there is no second copy for presentation. Both run a server
with a live kernel on CLIO's Python, started the same way.

## Server, page and kernel

- **The notebook file.** The person may name one. `marimo edit` on a name that does not
  exist yet starts an empty notebook in the workspace; `marimo run` needs the file to
  exist. A file that starts with a `# /// script` header is covered under `--sandbox`
  below.
- **The token.** Anyone who can reach a marimo server can run code in its kernel, and
  every account on this computer can reach a port on `127.0.0.1`, so the server always
  requires a token, as an app the same as for pairing. It lives in a file only this user
  can read, written by an ordinary `shell_bash` call that prints the file's path:

  ```bash
  TOKEN_FILE=$(umask 077 && mktemp) && \
    "$CLIO_PYTHON" -c 'import secrets; print(secrets.token_urlsafe(24))' > "$TOKEN_FILE" && \
    echo "$TOKEN_FILE"
  ```

  Keep the token file and `127.0.0.1` even where `marimo-pair`'s reference turns off
  authentication for discovery or binds every interface for WSL: without a token, other
  accounts on this computer can run code as the person, and binding beyond loopback opens
  the kernel to the network.
- **CLIO's theme.** CLIO publishes its resolved colors, fonts and light/dark mode at
  `CLIO_THEME_FILE`. `scripts/clio_marimo_theme.py` in this skill's folder turns that
  file into a `marimo/marimo.toml` (`[display] theme = "system"`, `custom_css`) and
  `marimo/clio-theme.css` inside a scratch `XDG_CONFIG_HOME`, and prints that directory:

  ```bash
  MARIMO_XDG=$("$CLIO_PYTHON" /path/to/use-marimo/scripts/clio_marimo_theme.py)
  ```

  Passing `XDG_CONFIG_HOME="$MARIMO_XDG"` on `marimo edit`, `marimo run` and
  `marimo export html-wasm` opens the notebook or app in CLIO's colors, typefaces and
  current light or dark mode instead of marimo's defaults, without leaving a
  `.marimo.toml` in the workspace. Because the stylesheet carries both the light and dark
  variants under `theme = "system"`, switching CLIO between Light and Dark flips an open
  marimo page live in place without reloading or losing cell state; switching to a
  different palette family (such as Cool/Neutral) updates `CLIO_THEME_FILE` and reaches
  marimo after re-running `clio_marimo_theme.py` and reloading the page, since marimo
  inlines `custom_css` into `<head>` when the page loads.
- **The server** runs in the background with `shell_bash` and `background=true`, bound to
  this computer only, on a free port, with that file as `TOKEN_FILE` and
  `XDG_CONFIG_HOME="$MARIMO_XDG"`. `MODE` is `edit` for pairing and `run` for an app:

  ```bash
  XDG_CONFIG_HOME="$MARIMO_XDG" "$CLIO_UV" run --no-project --python "$CLIO_PYTHON" \
    --with "marimo>=0.21.1" marimo MODE NOTEBOOK.py --headless --host 127.0.0.1 \
    -p PORT --token-password-file TOKEN_FILE
  ```

  Pairing adds `--skip-update-check`. An app adds `--watch`, which reloads the app when
  the notebook file changes.

  `CLIO_UV` and `CLIO_PYTHON` are the uv and the Python CLIO brings with it, so this
  works on a computer with neither installed, and the notebook runs on the interpreter
  `run_python` uses, with the same packages your scripts have. uv adds marimo in a layer
  of CLIO's own cache; nothing is installed into the person's environments or into
  CLIO's. For a notebook with its own `# /// script` header, `--sandbox` in the
  arguments, in either mode, makes marimo build the environment the header declares,
  with the `uv` it finds on `PATH`; a `PATH="$(dirname "$CLIO_UV"):$PATH"` prefix on the
  command makes that CLIO's.

  The shell waits for every process a command leaves running, so a server started with
  `&` or `nohup` inside an ordinary command keeps that command, and the turn, waiting;
  `background=true` returns a task handle and leaves the server running. The server is
  up once `curl -sf http://127.0.0.1:PORT/health` answers (`/api/sessions` needs the
  token).
- **The page** opens in the shared browser from `run_python`, with the token read from
  the file. Opening the page is what starts the notebook's kernel session, and the person
  sees it in the Browser tab. Without the browser, the person can open that address
  themselves.
  - For pairing: `page = await browser.open(f"http://127.0.0.1:PORT/?access_token={token}")`.
  - As an app, the page is content for the person, so it opens in app presentation, under
    the notebook's title and without the browser's address row:
    `page = await browser.open(f"http://127.0.0.1:PORT/?access_token={token}", label="THE NOTEBOOK'S TITLE", presentation="app")`.
- **The kernel** of a notebook open for pairing is reached through marimo-pair's scripts,
  run from its skill directory with `--url http://127.0.0.1:PORT` and the token in the
  environment, `MARIMO_TOKEN="$(cat TOKEN_FILE)"`; its server discovery lists only servers
  without a token, so `--url` is what finds this one. The skill describes the `help(cm)`
  inspection its interface expects first. Scratchpad code reads the live notebook; lasting
  changes go through `marimo._code_mode`, since edits to the `.py` file while it runs are
  not what the pairing kernel holds. An app's kernel is not edited: it runs the file as
  saved.

## Both at once

One notebook can be open for pairing and as an app at the same time: two servers on two
ports, each with its own kernel, both on the same file. Pairing saves to the file, and
the app server's `--watch` reloads the app from it. So a change goes in through the
pairing kernel, and its result is read in the app, which the person does not have to
reload. When the person looking at an app asks to see or change its code, the same file
opens for pairing in a second page and the app stays open.

With only the app open, a change to the `.py` file itself reaches the app through
`--watch`; `marimo check NOTEBOOK.py`, run with the same uv prefix, says whether the
edited file is still a valid notebook.

## Where results show

marimo draws tables and charts in widgets whose text a page snapshot does not include,
and it scrolls inside its own panel, so a page screenshot shows only the top of the
notebook. Cell status, errors and values of a notebook open for pairing are readable
through marimo-pair. An output as the person sees it, in either mode, comes from
scrolling it into view and screenshotting that element:
`out = page.get_by_text("A HEADING OR LABEL NEAR IT")`,
`await out.scroll_into_view_if_needed()`, `path = await out.screenshot()`, then
`view_image` on `path`. A second page joins the notebook as a reader, so the page you
opened is the one to use. A result saying `person_acted` means the person changed
something in the notebook, so earlier reads may be out of date.

An app shows no error text for a cell that failed: the cell's place is simply empty.
An empty place where a result belongs is read in the notebook open for pairing, or in
the server task's output.

A chart, a layout or anything judged by eye is easiest to improve from the screenshot
of its output after each change; the image shows what the next change needs to fix.

Each server keeps running between turns until its background task is cancelled, which
fits when the person is done with it or asks; its `TOKEN_FILE` is deleted with it.
