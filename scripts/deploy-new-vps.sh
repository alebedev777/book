#!/usr/bin/env bash
# Deploy the current Book application on a fresh VPS.
# Usage: ./scripts/deploy-new-vps.sh you@example.com [public-ip]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
EMAIL="${1:-}"
PUBLIC_IP="${2:-}"

if [[ "$(id -u)" != 0 ]]; then
  echo "Run as root: $0 you@example.com [public-ip]" >&2
  exit 1
fi
if [[ -z "$EMAIL" ]]; then
  echo "Usage: $0 you@example.com [public-ip]" >&2
  exit 1
fi

if ! command -v docker >/dev/null 2>&1 || ! command -v curl >/dev/null 2>&1; then
  apt-get update
  apt-get install -y ca-certificates curl
  if ! command -v docker >/dev/null 2>&1; then
    curl -fsSL https://get.docker.com | sh
  fi
fi

if [[ -z "$PUBLIC_IP" ]]; then
  PUBLIC_IP="$(curl -4 -fsS https://api.ipify.org)"
fi
DOMAIN="${PUBLIC_IP}.sslip.io"

cd "$ROOT"
[[ -f .env ]] || cp .env.example .env

set_env() {
  local key="$1" value="$2"
  if grep -q "^${key}=" .env; then
    sed -i "s#^${key}=.*#${key}=${value}#" .env
  else
    printf '\n%s=%s\n' "$key" "$value" >> .env
  fi
}

set_env DEPLOY_DOMAIN "$DOMAIN"
set_env MINI_APP_URL "https://${DOMAIN}/"
set_env API_PUBLIC_URL "https://${DOMAIN}"
set_env VITE_API_URL "https://${DOMAIN}"

if ! grep -q '^BOT_TOKEN=.' .env; then
  if [[ ! -t 0 ]]; then
    echo "BOT_TOKEN is missing in .env. Run this script interactively or set it first." >&2
    exit 1
  fi
  printf 'Telegram BOT_TOKEN (input is hidden): '
  read -r -s BOT_TOKEN
  printf '\n'
  [[ -n "$BOT_TOKEN" ]] || { echo "BOT_TOKEN is required." >&2; exit 1; }
  set_env BOT_TOKEN "$BOT_TOKEN"
fi

chmod +x scripts/init-letsencrypt.sh
./scripts/init-letsencrypt.sh "$EMAIL"
echo "Ready: https://${DOMAIN}/"
