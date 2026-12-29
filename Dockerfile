# syntax=docker/dockerfile:1
# Tailscale binaries are copied from the pinned upstream image;
# the runtime image is Alpine plus Python's standard library,
# which is all service/forward_app.py needs.
FROM tailscale/tailscale:v1.106.6 AS tailscale
FROM alpine:3.20

RUN apk add --no-cache ca-certificates iptables python3 \
  && mkdir -p /var/lib/tailscale /var/run/tailscale
COPY --from=tailscale /usr/local/bin/tailscaled /usr/local/bin/tailscaled
COPY --from=tailscale /usr/local/bin/tailscale /usr/local/bin/tailscale

WORKDIR /app
COPY service/ /app/service/

# Render sets $PORT; the defaults here only serve local runs.
ENV PORT=10000 \
    FORWARD_SOCKS_PORT=1055 \
    TS_STATE_DIR=/var/lib/tailscale

EXPOSE 10000
ENTRYPOINT ["/bin/sh", "/app/service/entrypoint.sh"]
