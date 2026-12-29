#!/bin/sh
# Entrypoint: join the tailnet in userspace mode, then serve.
#
# Render provides no TUN device, so tailscaled runs with
# --tun=userspace-networking. Its own SOCKS5 proxy (for outbound
# connections from inside the container toward the tailnet) is on
# a loopback port distinct from the forward endpoint's port.
set -eu

: "${TS_AUTHKEY:?TS_AUTHKEY must be set (a Tailscale auth key)}"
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

UP_ARGS="--auth-key=${TS_AUTHKEY} --accept-dns=false"
if [ -n "${TS_HOSTNAME:-}" ]; then
  UP_ARGS="$UP_ARGS --hostname=${TS_HOSTNAME}"
fi
# shellcheck disable=SC2086
tailscale --socket="$SOCKET" up $UP_ARGS

exec python3 /app/service/forward_app.py
