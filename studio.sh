#!/bin/sh
set -e
cd "$(dirname "$0")"

env_value() {
  sed -n "s/^$1=//p" .env | tail -n 1
}

compose() {
  files="-f compose.yaml"
  if [ -f /etc/cdi/nvidia.yaml ]; then
    files="$files -f compose.gpu.yaml"
  fi
  profiles="--profile studio"
  if [ "$(env_value DATABASE_HOST)" = "db" ]; then
    profiles="--profile storage $profiles"
  fi
  podman-compose $files $profiles "$@"
}

run_tests() {
  set -a
  . ./.env
  set +a
  podman build -q --target test -t studio-test studio >/dev/null
  podman run --rm --network host --env-file .env \
    -e DATABASE_HOST="$(echo "$DATABASE_HOST" | sed 's#^db$#127.0.0.1#')" \
    -e S3_ENDPOINT="$(echo "$S3_ENDPOINT" | sed 's#//s3:#//127.0.0.1:#')" \
    -v .:/repo:z -w /repo/studio studio-test python -m pytest -q "$@"
}

show_status() {
  podman ps -a --filter name=astroverso-studio_ --format '{{.Names}}\t{{.Status}}\t{{.Ports}}'
  code=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$(env_value STUDIO_PORT)/health" || true)
  echo "health: $code"
}

if [ ! -f .env ]; then
  echo "Falta o .env: cp .env.example .env e troque os toBeModified."
  exit 1
fi

command=${1:-help}
[ $# -gt 0 ] && shift

case "$command" in
  start) compose up -d --build ;;
  stop) compose down ;;
  restart) compose up -d --force-recreate studio ;;
  update) git pull && compose up -d --build --force-recreate studio ;;
  logs) podman logs -f --tail 100 astroverso-studio_studio_1 ;;
  status) show_status ;;
  test) run_tests "$@" ;;
  *)
    cat <<'EOF'
Uso: ./studio.sh <comando>

  start     sobe tudo (banco, S3 e app)
  stop      para tudo (os dados ficam em ./data/)
  restart   recria o app, relendo o .env
  update    git pull, refaz a imagem e recria o app
  logs      acompanha os logs do app
  status    mostra os containers e o /health
  test      roda os testes (aceita argumentos do pytest)
EOF
    ;;
esac
