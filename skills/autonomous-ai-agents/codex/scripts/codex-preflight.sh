#!/usr/bin/env bash
# codex-preflight.sh — Re-runnable pre-flight check for Codex CLI.
# Returns exit 0 only if every check passes.
#
# Usage:
#   bash scripts/codex-preflight.sh                # check everything
#   bash scripts/codex-preflight.sh --json         # machine-readable output
#
# Add as a hook in any Codex-touching skill to fail fast before
# promising the user that "Codex is ready."

set -u

fail=0
json_mode=0
if [[ "${1:-}" == "--json" ]]; then
    json_mode=1
fi

# 1. Binary on PATH (or in ~/.npm-global/bin, the common alt path)
binary=""
if command -v codex >/dev/null 2>&1; then
    binary="$(command -v codex)"
elif [[ -x "$HOME/.npm-global/bin/codex" ]]; then
    binary="$HOME/.npm-global/bin/codex"
fi

if [[ -z "$binary" ]]; then
    fail=1
    binary_status="MISSING"
    version="n/a"
else
    binary_status="OK"
    version="$(codex --version 2>/dev/null | head -1 || echo 'unknown')"
fi

# 2. State directory
state_dir="$HOME/.codex"
if [[ -d "$state_dir" ]]; then
    state_dir_status="OK"
else
    state_dir_status="MISSING"
    fail=1
fi

# 3. Auth file
auth_path="$state_dir/auth.json"
auth_mode="none"
if [[ -f "$auth_path" ]]; then
    auth_file_status="OK"
    if grep -q '"auth_mode"' "$auth_path" 2>/dev/null; then
        auth_mode="$(grep -oE '"auth_mode":\s*"[^"]+"' "$auth_path" | head -1 | cut -d'"' -f4)"
    fi
    # If auth_mode is "apikey" but the key is an OpenRouter sk-or-...,
    # that's a misconfiguration that we want to flag.
    if grep -q '"OPENAI_API_KEY":\s*"sk-or-' "$auth_path" 2>/dev/null; then
        auth_file_status="WARN_OPENROUTER_KEY"
    fi
else
    auth_file_status="MISSING"
    fail=1
fi

# 4. Trust store env var (for geo-bypass with local CA)
trust_store="${SSL_CERT_FILE:-${SSL_CERT_DIR:-}}"
if [[ -n "$trust_store" && -f "$trust_store" ]]; then
    trust_status="OK ($trust_store)"
else
    trust_status="NOT_SET"
    # Only a hard fail if a local CA is installed but the env var
    # is missing — i.e. user is using the geo-bypass stack but
    # forgot to export the var. Detect by checking the common path.
    if [[ -f "/usr/local/share/ca-certificates/openai-proxy-ca.crt" ]]; then
        trust_status="FAIL (local CA present but SSL_CERT_FILE not exported)"
        fail=1
    fi
fi

# 5. VPN + proxy hint (informational only, not a hard fail)
vpn_active="no"
if command -v wg >/dev/null 2>&1; then
    if wg show 2>/dev/null | grep -q "interface"; then
        vpn_active="yes"
    fi
fi

# Output
if [[ "$json_mode" -eq 1 ]]; then
    cat <<EOF
{"binary":"$binary_status","binary_path":"$binary","version":"$version","state_dir":"$state_dir_status","auth_file":"$auth_file_status","auth_mode":"$auth_mode","trust_store":"$trust_status","vpn_active":"$vpn_active","ready":$([[ $fail -eq 0 ]] && echo true || echo false)}
EOF
else
    echo "=== Codex CLI pre-flight ==="
    echo "  Binary:       $binary_status ($binary)"
    echo "  Version:      $version"
    echo "  State dir:    $state_dir_status"
    echo "  Auth file:    $auth_file_status"
    echo "  Auth mode:    $auth_mode"
    echo "  Trust store:  $trust_status"
    echo "  VPN active:   $vpn_active"
    echo ""
    if [[ $fail -eq 0 ]]; then
        echo "READY — Codex CLI is operational."
    else
        echo "NOT READY — see failures above. Common fixes:"
        echo "  - Install:    npm install -g @openai/codex"
        echo "  - Login:      codex login"
        echo "  - Geo-bypass: export SSL_CERT_FILE=/usr/local/share/ca-certificates/openai-proxy-ca.crt"
    fi
fi

exit $fail
