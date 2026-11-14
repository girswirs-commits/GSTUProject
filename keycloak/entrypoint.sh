#!/usr/bin/env bash
set -euo pipefail

# Fail fast: даже docker run не запустит стенд с пустыми секретами.
# Без кавычек, $, обратного слеша и переводов строк: эти значения попадут
# в JSON через встроенную подстановку переменных Keycloak.
for name in KC_DB_PASSWORD KC_BOOTSTRAP_ADMIN_PASSWORD APP_ADMIN_PASSWORD OIDC_RP_CLIENT_SECRET KEYCLOAK_SERVICE_CLIENT_SECRET; do
  value="${!name:-}"
  if [[ ! "$value" =~ ^[a-zA-Z0-9_-]{24,}$ ]]; then
    printf 'Variable %s must contain at least 24 characters: A-Z a-z 0-9 _ -\n' "$name" >&2
    exit 1
  fi
done
for name in KC_BOOTSTRAP_ADMIN_USERNAME; do
  value="${!name:-}"
  if [[ ! "$value" =~ ^[a-zA-Z0-9._-]+$ ]]; then
    printf 'Variable %s must be a nonempty ASCII username\n' "$name" >&2
    exit 1
  fi
done
# Ограниченный ASCII-формат email для безопасной подстановки в JSON.
# Полную проверку email импортируемых людей делает Django.
if [[ ! "${APP_ADMIN_EMAIL:-}" =~ ^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$ ]]; then
  printf 'APP_ADMIN_EMAIL must be a lowercase ASCII email address\n' >&2
  exit 1
fi
for name in APP_ORIGIN; do
  value="${!name:-}"
  if [[ ! "$value" =~ ^https?://[^\"\\\$[:space:]]+$ ]]; then
    printf 'Variable %s must be an HTTP(S) URL without quotes, backslashes, dollars or whitespace\n' "$name" >&2
    exit 1
  fi
done
case "${REALM_SSL_REQUIRED:-}" in
  none|external|all) ;;
  *) printf 'Set REALM_SSL_REQUIRED to none, external or all\n' >&2; exit 1 ;;
esac
exec /opt/keycloak/bin/kc.sh "$@"
