#!/usr/bin/env bash
set -euo pipefail

# Run on the VPS after copying deploy/hostinger/*.env templates.
ROOT="${ADMISSIONTEAM_ROOT:-/var/www/AdmissionTeam}"

if [[ ! -d "$ROOT/.git" ]]; then
  echo "Set ADMISSIONTEAM_ROOT to your git checkout (default /var/www/AdmissionTeam)."
  exit 1
fi

cd "$ROOT"
git pull --ff-only

if [[ -f deploy/hostinger/frontend.env.production.example ]] && [[ ! -f frontend/.env.production ]]; then
  echo "Create frontend/.env.production from deploy/hostinger/frontend.env.production.example first."
  exit 1
fi

set -a
# shellcheck disable=SC1091
[[ -f frontend/.env.production ]] && source frontend/.env.production
set +a

cd backend
if [[ -d .venv ]]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi
pip install -q -r requirements.txt
python manage.py migrate --noinput
python manage.py collectstatic --noinput

cd ../frontend
npm ci
npm run build

echo "Restart services (adjust if you use pm2 instead of systemd):"
echo "  sudo systemctl restart admissionteam-backend admissionteam-frontend nginx"