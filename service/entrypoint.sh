#!/bin/sh
# Entrypoint: join the tailnet in userspace mode, then serve.
#
# Render provides no TUN device, so tailscaled runs with
# --tun=userspace-networking. Its own SOCKS5 proxy (for outbound
# connections from inside the container toward the tailnet) is on
# a loopback port distinct from the forward endpoint's port.
set -eu

# Identity: with an OAuth client in the environment, bootstrap
# mints a one-off auth key and clears the stale nodes earlier
# starts left (the filesystem is ephemeral, so every start is a
# new node; clearing first keeps the node name stable). Without
# OAuth, a stored TS_AUTHKEY is the join credential.
AUTHKEY="${TS_AUTHKEY:-}"
if [ -n "${TS_OAUTH_CLIENT_ID:-}" ] && [ -n "${TS_OAUTH_CLIENT_SECRET:-}" ]; then
  if BOOTSTRAP_KEY="$(python3 /app/service/tailnet_bootstrap.py)"; then
    AUTHKEY="$BOOTSTRAP_KEY"
  fi
fi
: "${AUTHKEY:?an auth key source must be set (TS_OAUTH_CLIENT_ID and TS_OAUTH_CLIENT_SECRET, or TS_AUTHKEY)}"
STATE_DIR="${TS_STATE_DIR:-/var/lib/tailscale}"
SOCKET="/var/run/tailscale/tailscaled.sock"
TAILNET_PROXY_PORT="${TS_PROXY_PORT:-1056}"

mkdir -p "$STATE_DIR" /var/run/tailscale

tailscaled \
  --tun=userspace-networking \
  --state="$STATE_DIR/tailscaled.state" \
  --socket="$SOCKET" \
  --socks5-server="127.0.0.1:${TAILNET_PROXY_PORT}" \
  &

# Wait for the daemon socket, then join. The auth key arrives only
# through the environment; it is never written to disk by this
# script (tailscaled's own state file is its normal persistence).
for _ in $(seq 1 50); do
  [ -S "$SOCKET" ] && break
  sleep 0.2
done

UP_ARGS="--auth-key=${AUTHKEY} --accept-dns=false"
if [ -n "${TS_HOSTNAME:-}" ]; then
  UP_ARGS="$UP_ARGS --hostname=${TS_HOSTNAME}"
fi
# shellcheck disable=SC2086
tailscale --socket="$SOCKET" up $UP_ARGS

exec python3 /app/service/forward_app.py
