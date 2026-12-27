#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

git status -sb
git diff --stat

git add -A
git reset HEAD -- .env secrets backend/celerybeat-schedule output/ miniapp/dist node_modules 2>/dev/null || true
git reset HEAD -- ':(glob)**/*.tsbuildinfo' ':(glob)**/__pycache__/**' 2>/dev/null || true

if git diff --quiet && git diff --cached --quiet && [ -z "$(git status --porcelain)" ]; then
  echo "Нет новых изменений для коммита."
else
  git commit -m "$(cat <<'EOF'
Закрыть правки UI-QA в мини-приложении и согласовать API героя для раскатки v1.1.
EOF
)"
fi

git push -u origin HEAD
git log -3 --oneline