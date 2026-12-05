#!/usr/bin/env bash
# Run interactively; OAuth is handled wholly by the Codex CLI.
set -eu
umask 077
state="$HOME/easysudoku-eval"
cli="$state/bin/package/vendor/x86_64-unknown-linux-musl/bin/codex"
export HOME="$state/oauth/home"
export CODEX_HOME="$state/oauth/codex-home"
mkdir -p "$HOME" "$CODEX_HOME"
if [ ! -e "$CODEX_HOME/config.toml" ]; then
    cat > "$CODEX_HOME/config.toml" <<'CONFIG'
# EasySudoku evaluation config
forced_login_method = "chatgpt"
cli_auth_credentials_store = "file"
[features]
memories = false
[memories]
use_memories = false
generate_memories = false
CONFIG
fi
cd "$HOME"
exec "$cli" -c 'cli_auth_credentials_store="file"' -c 'forced_login_method="chatgpt"' login "$@"
