#!/usr/bin/env bash
# One-shot VPS setup. Run on the server as the deploy user (e.g. shridhanya):
#   curl -fsSL https://raw.githubusercontent.com/Shridhanya77/AdmissionTeam/main/deploy/hostinger/bootstrap.sh | bash
set -euo pipefail

ROOT="${ADMISSIONTEAM_ROOT:-$HOME/AdmissionTeam}"
REPO="${ADMISSIONTEAM_REPO:-https://github.com/Shridhanya77/AdmissionTeam.git}"
BRANCH="${ADMISSIONTEAM_BRANCH:-main}"
HOST="${ADMISSIONTEAM_HOST:-admissionteam.191-215-52-117.nip.io}"
SITE_URL="http://${HOST}"

echo "==> AdmissionTeam bootstrap (ROOT=$ROOT)"

if ! command -v git >/dev/null; then
  echo "Install git first: sudo apt update && sudo apt install -y git"
  exit 1
fi

if [[ ! -d "$ROOT/.git" ]]; then
  git clone --branch "$BRANCH" "$REPO" "$ROOT"
fi
cd "$ROOT"
git fetch origin "$BRANCH"
git checkout "$BRANCH"
git pull --ff-only origin "$BRANCH"

# --- Backend ---
cd "$ROOT/backend"
if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt

if [[ ! -f .env ]]; then
  SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
  cat > .env <<EOF
DEBUG=False
SECRET_KEY=${SECRET}
DATABASE_URL=sqlite:///${ROOT}/backend/db.sqlite3
ALLOWED_HOSTS=${HOST},127.0.0.1,localhost
FRONTEND_URL=${SITE_URL}
PUBLIC_FRONTEND_URL=${SITE_URL}
PUBLIC_SITE_URL=${SITE_URL}
SECURE_SSL_REDIRECT=False
EOF
  echo "Wrote backend/.env with SQLite. Edit DATABASE_URL for Postgres if needed."
fi

python manage.py migrate --noinput
python manage.py collectstatic --noinput

# --- Frontend ---
cd "$ROOT/frontend"
if [[ ! -f .env.production ]]; then
  cp "$ROOT/deploy/hostinger/frontend.env.production.example" .env.production
  sed -i "s|admissionteam.191-215-52-117.nip.io|${HOST}|g" .env.production 2>/dev/null || \
    sed -i '' "s|admissionteam.191-215-52-117.nip.io|${HOST}|g" .env.production
fi

set -a
# shellcheck disable=SC1091
source .env.production
set +a

if ! command -v npm >/dev/null; then
  echo "Install Node 22 (nvm or nodesource), then re-run this script."
  exit 1
fi

npm ci
npm run build

# --- Process manager hints ---
if command -v systemctl >/dev/null && [[ -w /etc/systemd/system 2>/dev/null || -n "${SUDO_USER:-}" ]]; then
  echo "Install systemd units (may need sudo):"
  echo "  sudo cp deploy/hostinger/systemd/*.service /etc/systemd/system/"
  echo "  sudo sed -i 's|/var/www/AdmissionTeam|'"$ROOT"'|g' /etc/systemd/system/admissionteam-*.service"
  echo "  sudo systemctl daemon-reload && sudo systemctl enable --now admissionteam-backend admissionteam-frontend"
fi

echo ""
echo "Start manually if needed:"
echo "  cd $ROOT/backend && source .venv/bin/activate && gunicorn config.wsgi:application --bind 127.0.0.1:8000 --daemon"
echo "  cd $ROOT/frontend && npm run start -- --port 3000 --hostname 127.0.0.1 &"
echo ""
echo "Nginx: sudo cp $ROOT/deploy/hostinger/nginx-single-next.conf /etc/nginx/sites-available/admissionteam"
echo "       sudo ln -sf /etc/nginx/sites-available/admissionteam /etc/nginx/sites-enabled/"
echo "       sudo nginx -t && sudo systemctl reload nginx"
echo ""
echo "Verify: curl -s http://127.0.0.1:8000/healthz && curl -s http://127.0.0.1:3000/backend-api/cms/config/ | head -c 120"