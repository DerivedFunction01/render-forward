# Decision 0001: Render service type and forward form

## Question

Which Render service type should carry a Tailscale forward that is
used episodically, and in what form should the forward endpoint be
exposed?

## Determination

A free Docker web service (`type: web`, `runtime: docker`,
`plan: free`), with the HTTP port doubling as the wake target and
the Render health check path, and a SOCKS5 listener as the forward
endpoint. This is the service `render.yaml` declares.

## Basis

Render's own documentation and pricing, read at adoption:

- Only web services on the Free compute plan spin down after
  inactivity (15 minutes without inbound traffic) and spin up on
  the next HTTP request, in about one minute. Paid compute plans
  do not spin down. Source: Render docs, "Do Render apps sleep or
  have cold starts?"
- Free plans exist for web services, Postgres, and Key Value.
  Background workers and private services have no free plan.
  Source: Render docs, "Deploy for Free" and the pricing page.
- A free web service is 0.1 CPU and 512 MB RAM, inside a workspace
  allowance of 750 free instance hours per calendar month; a
  spun-down service consumes none. Source: Render pricing page.
- A background worker receives no incoming network traffic and has
  no HTTP port, so nothing outside Render can ping it awake, and
  it bills continuously. A private service is reachable only from
  other services in the same Render account, so a consumer outside
  Render cannot reach its endpoint at all.

## Alternatives priced

| Option | Monthly cost | Sleeps and wakes on HTTP | Reachable by an outside consumer | Verdict |
| --- | --- | --- | --- | --- |
| Free Docker web service | $0 within the 750 hour workspace allowance | Yes, after 15 idle minutes, about one minute to wake | Yes, public URL for waking; tailnet for the forward | Picked |
| Paid web service (Starter) | $7 per service | No, always on | Yes | Rejected: pays for idle hours the episodic use does not need |
| Background worker (Starter) | $7 per service | No, and no HTTP port to wake with | No incoming network traffic | Rejected: no free plan, no wake path |
| Private service (Starter) | $7 per service | No | Only from other Render services | Rejected: the consumer is not a Render service |

Prices are Render list prices at the reading date; the estimate
discipline for this repo is the starter's supervision-rules
Estimates passage, which this record cites rather than restates.

## Forward form

SOCKS5, not an SSH dynamic forward.

- The consumer side of a forward already terminates in a SOCKS
  listener; a SOCKS endpoint is the form it dials. An SSH dynamic
  forward would additionally require running an SSH server in the
  image and distributing a key pair for it, a second credential
  system beside the tailnet itself.
- Tailnet membership is the access boundary: in userspace
  networking mode, tailscaled forwards connections that arrive
  over the tailnet to the same port on localhost, and Render
  routes no public traffic to any port except `$PORT`. The SOCKS
  port is therefore reachable only by tailnet peers and inside
  the container.
- The SOCKS5 server carries no authentication of its own, by
  design, for the reason above. That reasoning fails if the port
  is ever exposed publicly; the blueprint exposes no port but
  `$PORT`.

## Networking mode

Userspace networking (`--tun=userspace-networking`). Render
provides no `/dev/net/tun` device and no `NET_ADMIN` capability,
so kernel networking is unavailable. In userspace mode local
applications reach the tailnet only through a proxy; this image
uses that mode in both directions:

- Inbound: tailnet peers connect to the node's tailnet address on
  the SOCKS port; tailscaled forwards the connection to the SOCKS5
  server on localhost, which dials out through the service's own
  egress.
- Outbound from inside the container, if ever needed, goes through
  the tailscaled SOCKS5 proxy the entrypoint also starts on a
  separate loopback port.

## Wake budget

Render states about one minute for a free service spin-up. The
node must also start tailscaled and join the tailnet before the
SOCKS endpoint answers. The client budget is 90 seconds end to
end, which prices both legs with headroom; the wake test, when it
runs, records the measured figure in `docs/render-setup.md`.

## Exit property, stated once

Traffic forwarded through this service exits from a Render
datacenter address. Whether a downstream system accepts that exit
is untested and is not assumed by anything in this repo; wiring a
consumer to this forward is a separate act in that consumer's own
repo, taken with that knowledge.
