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
| `TS_AUTHKEY` | waiting item 1 | (secret, never in this repo) |
| `PORT` | Render | (assigned by the platform) |

## Waiting items (account holder only)

1. Tailscale auth key: in the Tailscale admin console, Settings,
   Keys, generate an auth key (reusable is appropriate for a
   service that rejoins after every spin-down), then set it as
   the service's `TS_AUTHKEY` environment variable in the Render
   dashboard, or hand it to the setup script's environment. Also
   disable key expiry for the resulting node (Machines, the
   node's menu, Disable key expiry), so a spun-down service is
   not locked out when its key ages.
2. Render sign-in and approvals: sign in to Render (a saved login
   exists for the account), approve the GitHub connection if the
   blueprint flow asks, and create an API key if the scripted API
   route is wanted. Any approval card the flow raises inside the
   account holder's away window is expected-waiting, not a stall.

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
- Wake test: the cold form (ping from spun-down, measure time
  to tailnet-reachable against the 90 second budget) is armed
  and its measured result lands here when it completes.
