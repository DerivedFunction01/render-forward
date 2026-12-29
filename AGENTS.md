# tailnet-render-forward: agent entry point

Read in order: `README.md`, `docs/decisions/0001-render-service-type.md`,
`docs/roles.md`, then the surface you are changing.

This repo is a standalone service: a Docker image that joins a
tailnet in userspace networking mode and serves a SOCKS5 forward
endpoint to tailnet peers, plus a minimal HTTP responder on the
platform port. It carries no other programme's code, names, or data.

Hard rules:

- No secret in tracked content, ever. Every credential and every
  real name or address arrives through environment variables at
  run time; tracked files name variables, never values.
- No live specifics in tracked content: no owner name, no real
  hostnames, tailnet names, or account identifiers.
- Runtime state lives under `var/` and is never tracked.
- The gate is `python3 check.py`, run from the repo root; the
  check machinery and scanners sync down from the spec starter
  and are not edited here.
- The service must run without a TUN device: tailscaled runs in
  userspace networking mode only.

<!-- spec-sync:supervision-rules -->
<!-- /spec-sync:supervision-rules -->
