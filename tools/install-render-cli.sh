#!/bin/sh
# Install the pinned Render CLI into var/tools/ (untracked).
#
# The asset name form is the upstream release form used by the
# project's own installer: cli_<version>_<os>_<arch>.zip holding a
# cli_v<version> binary, renamed here to `render`.
set -eu

VERSION="${RENDER_CLI_VERSION:-2.46.1}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/var/tools"
mkdir -p "$DEST"
if [ -x "$DEST/render" ] && "$DEST/render" --version 2>/dev/null | grep -q "$VERSION"; then
  echo "render CLI $VERSION already installed at $DEST/render"
  exit 0
fi

OS="$(uname -s | tr '[:upper:]' '[:lower:]')"
case "$(uname -m)" in
  x86_64) ARCH=amd64 ;;
  arm64 | aarch64) ARCH=arm64 ;;
  *) echo "unsupported architecture: $(uname -m)" >&2; exit 1 ;;
esac

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
URL="https://github.com/render-oss/cli/releases/download/v${VERSION}/cli_${VERSION}_${OS}_${ARCH}.zip"
echo "downloading $URL"
curl -fsSL "$URL" -o "$TMP/cli.zip"
unzip -o "$TMP/cli.zip" -d "$TMP" >/dev/null
BIN="$(find "$TMP" -type f -name 'cli_v*' | head -n 1)"
[ -n "$BIN" ] || { echo "CLI binary not found in the release archive" >&2; exit 1; }
cp "$BIN" "$DEST/render"
chmod +x "$DEST/render"
"$DEST/render" --version
