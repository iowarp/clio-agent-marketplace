# Coding Agent (`clio-coder`) Plugin

Declares CLIO's ACP connection to the standalone `clio_coder` package (powered by
`vercel-labs/fx`).

- **No core coupling**: `src/clio_agent` never imports `clio_coder`. Installing
  this trusted plugin dynamically loads `clio_coder.launcher:FxCoderLauncher`.
- **Single sign-in**: Model inference and `/v1/models` flow through CLIO's
  vault-backed loopback model proxy (`clio_proxy`), with no separate login.
- **Settings**: Session config options from `fx` (`configOptions`,
  `session/set_config_option`, `config_option_update`) render through CLIO's
  shared External Agent Settings component.
- **Platform availability**:
  - Linux / macOS: runs the pinned, SHA-256-verified `fx` binary natively.
  - Windows (interim): runs the pinned Linux `fx` binary inside WSL2 with
    mirrored networking and two-way Windows/WSL path mapping. If WSL, a WSL2
    distro, mirrored networking, or pinned `fx` is missing, the plugin shows as
    unavailable with the exact missing requirement on hover.
