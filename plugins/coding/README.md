# Coding Agent (`clio-coder`) Plugin

Declares CLIO's ACP connection to the standalone `clio_coder` package (powered by
`vercel-labs/fx`).

- **No core coupling**: `src/clio_agent` never imports `clio_coder`. Installing
  this trusted plugin dynamically loads `clio_coder.launcher:CoderLauncher`.
  Direct sessions and the optional `coder` child both start the installed
  `clio-coder acp` executable. A missing installation is an error, even when
  the engine is installed separately.
- **Single sign-in**: Model inference and `/v1/models` flow through CLIO's
  vault-backed loopback model proxy (`clio_proxy`), with no separate login.
- **Settings**: Session config options from `clio-coder` (`configOptions`,
  `session/set_config_option`, `config_option_update`) render through CLIO's
  shared External Agent Settings component.
- **Platform availability**:
  - Linux / macOS: `clio-coder` runs its pinned, SHA-256-verified engine natively.
  - Windows (interim): `clio-coder.exe` starts the pinned Linux engine inside WSL2 with
    mirrored networking and two-way Windows/WSL path mapping. If WSL, a WSL2
    distro, mirrored networking, or pinned `fx` is missing, the plugin shows as
    unavailable with the exact missing requirement on hover.
