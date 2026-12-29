# render-forward

A Tailscale forward that runs as a Render web service.

The image starts `tailscaled` in userspace networking mode (Render
provides no TUN device), joins the tailnet from an auth key supplied
as an environment variable, and serves two listeners inside the
container:

| Listener | Port source | Purpose |
| --- | --- | --- |
| HTTP responder | `$PORT` | Wake pings and the Render health check (`/healthz`) |
| SOCKS5 server | `$FORWARD_SOCKS_PORT` (default 1055) | The forward endpoint, reached by tailnet peers |

In userspace mode, connections arriving over the tailnet are
forwarded to the same port on localhost, so a tailnet peer that
connects to this node's tailnet address on the SOCKS port reaches
the SOCKS5 server, which dials the destination out through the
service's own network egress. The exit address is therefore the
hosting datacenter's, not a residential address; whether any given
downstream system accepts that exit is a property of that system
and is not assumed anywhere in this repo.

The service type, its pricing basis, and the forward form are
recorded in `docs/decisions/0001-render-service-type.md`.

## Wake and use

The service sleeps when idle. A consumer wakes it and waits for
the forward with the bundled client:

```sh
FORWARD_PUBLIC_URL=https://<service-public-url> \
FORWARD_TAILNET_HOST=<node-tailnet-address> \
python3 scripts/wake_forward.py
```

The client pings the public URL, waits inside a 90 second budget
for the HTTP responder, then probes the SOCKS endpoint over the
tailnet until it answers or the budget expires. Exit code 0 means
the forward is reachable.

## Configuration

All configuration is environment variables. No default carries a
real value.

| Variable | Required | Meaning |
| --- | --- | --- |
| `TS_OAUTH_CLIENT_ID` | one of the two sources | Tailscale OAuth client for per-start key minting |
| `TS_OAUTH_CLIENT_SECRET` | with the ID | OAuth client secret (never in this repo) |
| `TS_AUTHKEY` | fallback source | Stored Tailscale auth key, used when OAuth is unset |
| `TS_DEVICE_TAG` | with a tagged OAuth client | Tag the minted key carries (the node is tag-owned) |
| `TS_HOSTNAME` | no | Tailnet hostname for this node |
| `PORT` | set by Render | HTTP responder port |
| `FORWARD_SOCKS_PORT` | no | SOCKS5 listen port (default 1055) |
| `TS_STATE_DIR` | no | tailscaled state directory (default `/var/lib/tailscale`) |
| `FORWARD_PUBLIC_URL` | client only | Public URL of the service, for waking |
| `FORWARD_TAILNET_HOST` | client only | Tailnet address peers dial for the SOCKS endpoint |
| `WAKE_BUDGET_SECS` | client only | Wake budget in seconds (default 90) |

## Setup and deploy

Each start is a fresh node because the container filesystem is
ephemeral. With the OAuth pair set, `service/tailnet_bootstrap.py`
deletes the stale nodes earlier starts left under the hostname
and mints a one-off auth key per start, so the node name stays
stable across cold starts and no stored key can expire.

`scripts/setup_render.sh` creates the service from `render.yaml`
and sets non-secret environment variables by name; secret values
are supplied at run time in the caller's environment and are never
written to disk in this repo. `tools/install-render-cli.sh`
installs the pinned Render CLI into `var/tools/`. The route that
actually worked, and the named dashboard fallback, are recorded in
`docs/render-setup.md`.

## Gate

```sh
python3 init_venv.py
python3 check.py
```
