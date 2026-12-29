#!/bin/sh
# Create or update the Render service and set its environment.
#
# Route of record (see docs/render-setup.md): the Render REST API
# is used for service creation and environment variables, because
# blueprint creation itself is a dashboard act; the Render CLI is
# used for validation, listing, and deploys where it supports
# them. Secret values come from this process's environment at run
# time and are never written to disk in this repo.
#
# Required environment:
#   RENDER_API_KEY   Render API key (Account Settings > API Keys)
# Optional environment:
#   RENDER_OWNER_ID  workspace/owner id; defaults to the first
#                    owner the API returns for the account
#   TS_AUTHKEY       when set, stored as the service's auth key;
#                    when unset, that variable is left for the
#                    dashboard step named in docs/render-setup.md
#   GITHUB_REPO_URL  repo URL Render builds from; defaults to
#                    this checkout's origin remote
set -eu

: "${RENDER_API_KEY:?RENDER_API_KEY must be set}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
API="https://api.render.com/v1"
AUTH="Authorization: Bearer $RENDER_API_KEY"
SERVICE_NAME="tailnet-render-forward"

REPO_URL="${GITHUB_REPO_URL:-$(git -C "$ROOT" remote get-url origin)}"

OWNER_ID="${RENDER_OWNER_ID:-}"
if [ -z "$OWNER_ID" ]; then
  OWNER_ID="$(curl -fsS -H "$AUTH" "$API/owners?limit=1" \
    | python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["owner"]["id"])')"
fi

EXISTING_ID="$(curl -fsS -H "$AUTH" "$API/services?name=$SERVICE_NAME&ownerId=$OWNER_ID" \
  | python3 -c 'import json,sys
rows = json.load(sys.stdin)
print(rows[0]["service"]["id"] if rows else "")')"

if [ -z "$EXISTING_ID" ]; then
  echo "creating service $SERVICE_NAME from $REPO_URL"
  SERVICE_ID="$(python3 - "$OWNER_ID" "$REPO_URL" <<'PY' | curl -fsS -X POST -H "$AUTH" -H 'Content-Type: application/json' -d @- "$API/services" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])'
import json, sys
owner_id, repo = sys.argv[1], sys.argv[2]
print(json.dumps({
    "type": "web_service",
    "name": "tailnet-render-forward",
    "ownerId": owner_id,
    "repo": repo,
    "branch": "main",
    "plan": "free",
    "region": "oregon",
    "envSpecificDetails": {"buildPlan": "starter"},
    "serviceDetails": {
        "env": "docker",
        "healthCheckPath": "/healthz",
        "plan": "free",
        "region": "oregon",
    },
}))
PY
)"
else
  SERVICE_ID="$EXISTING_ID"
  echo "service already exists: $SERVICE_ID"
fi
echo "service id: $SERVICE_ID"

# Environment variables: names and non-secret values are stated
# here; the secret value rides the caller's environment only.
python3 - "$SERVICE_ID" <<'PY'
import json, os, sys, urllib.request

service_id = sys.argv[1]
api = "https://api.render.com/v1"
variables = [
    {"key": "TS_HOSTNAME", "value": "tailnet-render-forward"},
    {"key": "FORWARD_SOCKS_PORT", "value": "1055"},
]
if os.environ.get("TS_AUTHKEY"):
    variables.append({"key": "TS_AUTHKEY", "value": os.environ["TS_AUTHKEY"]})
body = json.dumps(variables).encode()
request = urllib.request.Request(
    f"{api}/services/{service_id}/env-vars",
    data=body,
    method="PUT",
    headers={
        "Authorization": f"Bearer {os.environ['RENDER_API_KEY']}",
        "Content-Type": "application/json",
    },
)
with urllib.request.urlopen(request) as response:
    print(f"env vars set ({response.status}): "
          + ", ".join(v["key"] for v in variables))
if not os.environ.get("TS_AUTHKEY"):
    print("TS_AUTHKEY not in environment: left unset on the service; "
          "see the waiting items in docs/render-setup.md")
PY

echo "done. Deploys run on push to main, or: var/tools/render deploys create $SERVICE_ID"
