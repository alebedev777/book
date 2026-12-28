#!/usr/bin/env bash
# Прод на VPS: git pull + пересборка backend (api, worker, bot, manager-bot, beat) и miniapp.
# Запуск из любого места:
#   /opt/book/scripts/deploy-prod.sh
#   ./scripts/deploy-prod.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

COMPOSE=(docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile miniapp)
BRANCH="${1:-main}"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

echo "→ git pull origin $BRANCH"
git pull origin "$BRANCH"
echo "   $(git log -1 --oneline)"

echo "→ alembic upgrade head"
"${COMPOSE[@]}" up -d --build postgres
"${COMPOSE[@]}" run --rm --build migrate

echo "→ docker compose build & up (api, worker, bot, manager-bot, beat, miniapp)"
"${COMPOSE[@]}" up -d --build api worker bot manager-bot beat miniapp

echo "→ nginx (пересоздать, чтобы не ловить 502 после смены IP miniapp)"
"${COMPOSE[@]}" up -d --force-recreate nginx

if [[ -n "${DEPLOY_DOMAIN:-}" ]]; then
  echo "→ проверка https://${DEPLOY_DOMAIN}/"
  code="$(curl -s -o /dev/null -w '%{http_code}' -k "https://${DEPLOY_DOMAIN}/" || true)"
  echo "   HTTP $code"
fi

echo "✓ Готово. Мини-апп в Telegram лучше открыть заново (кэш фронта)."