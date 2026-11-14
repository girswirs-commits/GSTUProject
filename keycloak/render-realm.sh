#!/usr/bin/env bash
set -euo pipefail
# Поддерживаем только отдельные строки с //, как в нашем JSONC-исходнике.
# Содержимое JSON-строк (например http://...) никогда не изменяем.
# Inline-комментарии, /* ... */ и trailing commas не поддерживаются.
if [[ $# -ne 2 || "$1" == "$2" ]]; then
  printf 'Usage: bash render-realm.sh input.jsonc output.json (different paths)\n' >&2
  exit 1
fi
while IFS= read -r line || [[ -n "$line" ]]; do
  if [[ ! "$line" =~ ^[[:space:]]*// ]]; then
    printf '%s\n' "$line"
  fi
done < "$1" > "$2"
