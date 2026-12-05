#!/usr/bin/env bash
# Run from WSL/Linux x86_64. Installs only the pinned CLI and the tested local wheel.
set -euo pipefail
umask 077
root=$(cd "$(dirname "$0")/.." && pwd)
state="$HOME/easysudoku-eval"
mkdir -p "$state/bin"
cd "$state/bin"
version=0.159.2
curl --fail --location --retry 2 "https://registry.npmjs.org/@openai/codex/-/codex-$version-linux-x64.tgz" -o codex.tgz
expected='RrCZ1X52wpa1lOsXtCtSyhjOFdQPh7LH5Ccv8HsKmd/2UXbUwxXFqWXFK3JzatquUNGtW/TLox5Y7qVOGkV0/Q=='
test "$(openssl dgst -sha512 -binary codex.tgz | base64 -w0)" = "$expected"
tar -xzf codex.tgz
package/vendor/x86_64-unknown-linux-musl/bin/codex --version
if command -v uv >/dev/null; then
    if [ ! -x "$state/mcp-env/bin/python" ]; then
        uv venv --python /usr/bin/python3 "$state/mcp-env"
    fi
    uv pip install --reinstall-package easysudoku-mcp --python "$state/mcp-env/bin/python" "$root"
else
    python3 -m venv "$state/mcp-env"
    "$state/mcp-env/bin/python" -m pip install "$root"
fi
