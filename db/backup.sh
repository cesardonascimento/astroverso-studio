#!/bin/sh
set -eu

DIR=/backups
KEEP=30
DUE_AFTER_MINUTES=1440
CHECK_EVERY_SECONDS=900

prune() {
  ls -1t "${DIR:?}"/*.dump 2>/dev/null | tail -n +$((KEEP + 1)) | xargs -r rm -f --
}

dump() {
  until pg_isready -q; do sleep 5; done
  file="$DIR/$PGDATABASE-$(date +%Y%m%d-%H%M).dump"
  pg_dump -Fc -f "$file.partial"
  mv "$file.partial" "$file"
  echo "backup: $(basename "$file") ($(du -h "$file" | cut -f1))"
  prune
}

due() {
  [ -z "$(find "$DIR" -maxdepth 1 -name '*.dump' -mmin -"$DUE_AFTER_MINUTES")" ]
}

case "${1:-loop}" in
  now) dump ;;
  loop)
    rm -f "${DIR:?}"/*.partial
    while true; do
      if due; then
        dump || echo "backup falhou"
      fi
      sleep "$CHECK_EVERY_SECONDS"
    done
    ;;
esac
