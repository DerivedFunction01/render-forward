# Render setup: route of record

## What was tested

- Render CLI: pinned v2.46.1, installed by
  `tools/install-render-cli.sh` into `var/tools/` and run from
  this repo's machine. The binary works: `render --version`,
  `render --help`, and the `blueprints` subcommand surface all
  answer. Every account-touching command, including
  `render blueprints validate render.yaml`, requires an
  authenticated workspace: without one the CLI answers "no
  workspace specified". Authentication is `render login`
  (dashboard OAuth) or a `RENDER_API_KEY` environment variable.
- Render REST API: `https://api.render.com/v1`, bearer
  `RENDER_API_KEY`. `scripts/setup_render.sh` uses it to find or
  create the service and to PUT its environment variables,
  because blueprint creation itself is a dashboard act (New,
  Blueprint) and the CLI's blueprint create is a public-alpha
  surface. The API route therefore needs an API key the account
  holder creates under Account Settings, API Keys.
- Dashboard fallback, named: sign in at dashboard.render.com,
  New, Blueprint, connect this repo, accept the `render.yaml`
  plan (free web service), then set the environment variables
  below under the service's Environment tab. This is also the
  route that completes the two waiting items.

## Service settings of record

| Setting | Value |
| --- | --- |
| Type | Web service, Docker runtime |
| Plan | Free |
| Region | Oregon (from `render.yaml`) |
| Branch | `main` |
| Health check path | `/healthz` |
| Auto-deploy | On push to `main` |

## Environment variables

| Variable | Set by | Value |
| --- | --- | --- |
| `TS_HOSTNAME` | script / blueprint | `render-forward` |
| `FORWARD_SOCKS_PORT` | script / blueprint | `1055` |
| `TS_OAUTH_CLIENT_ID` | dashboard | (the trust credential's ID) |
| `TS_OAUTH_CLIENT_SECRET` | dashboard | (secret, never in this repo) |
| `TS_DEVICE_TAG` | blueprint | the service's tailnet tag |
| `TS_AUTHKEY` | dashboard | (fallback join key, secret) |
| `PORT` | Render | (assigned by the platform) |

## Standing credentials

The service joins per start through the OAuth trust
credential named for the service in the Tailscale console
(scopes: devices core and auth keys, write, both bound to the
service tag); the bootstrap flow is in the verification record
below. The stored `TS_AUTHKEY` is a fallback only. No account
holder items are outstanding.

## Verification record

- Repo gate: `python3 check.py --all` green (ruff clean, scanners
  31/31 clean, 5 tests passed). Layout check clean against the
  pushed tree; starter sync recheck 64 ok, 0 problems.
- Service created: the dashboard blueprint route (named fallback
  above) is the route that worked: the repo was already
  authorized, no new GitHub App install was requested, and the
  blueprint created the service at the rename commit with every
  setting in the table above. The service's own URL and ID live
  in the dashboard and in the consumer's environment, not here.
- Docker image build: Render's build of this Dockerfile
  succeeded at the first deploy (build and layer push completed,
  then "Deploying"). A local build was also attempted on the
  authoring machine with a temporary dockerd and is blocked
  there at the base-image pull (the egress proxy drops registry
  TLS for Docker Hub, GHCR, and the GCR mirror alike); the local
  venue machines read off-mesh at placement time. The Render
  build is the production build and it stands as the build
  verification.
- First deploy runtime: exited at startup on the unset
  `TS_AUTHKEY`, exactly waiting item 1; no other failure. The
  entrypoint's refusal is the designed behavior.
- Auth key and live deploy: on the account holder's direct
  instruction, the key was generated in the Tailscale admin
  console (reusable, non-ephemeral) and set on the service
  inside one browser session; the value never entered this repo
  or the chat. The redeploy reached Live, the health check
  answers 200, the node stands Connected in the tailnet with
  key expiry disabled, and waiting item 1 is discharged.
- End-to-end forward test (warm): from a tailnet peer, the
  node's HTTP responder answered over the tailnet, the SOCKS5
  greeting and CONNECT succeeded, and a forwarded request to a
  public echo service returned a hosting-provider egress
  address, not a residential one: the forward works, with the
  exit property decision 0001 states. Addresses themselves are
  environment facts and are not recorded here.
- Per-start identity: the first cold start exposed the defect
  this design now cures: ephemeral state meant the restart
  registered as a suffixed node at a new address while the
  original stood stale. The cure is `service/tailnet_bootstrap.py`
  in the entrypoint: with a Tailscale OAuth client in the
  environment (scopes: devices core write, auth keys write,
  both bound to the service's own tag), each start exchanges
  the client for a token, deletes the stale nodes under the
  service hostname, and mints a one-off preauthorized auth key
  carrying the service tag. The stored `TS_AUTHKEY` remains as
  a fallback join credential only.
- Wake test (cold, measured): from spun-down (the edge answered
  502), a public wake ping brought the service up and the
  SOCKS endpoint answered a tailnet peer after 37.1 seconds,
  inside the 90 second budget. The woken start had deleted the
  previous node and registered with the clean service name;
  exactly one node for the service stood in the tailnet before
  and after. A forwarded request in the same pass again exited
  from the hosting provider's address range.
