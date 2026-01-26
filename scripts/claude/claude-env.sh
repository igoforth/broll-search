#!/usr/bin/env bash
# Claude Code environment setup script
# Configure in .claude/settings.local.json:
#   { "env": { "CLAUDE_ENV_FILE": "/home/igoforth/.local/src/ai_broll/scripts/claude/claude-env.sh" } }

SCRIPT_PATH="${BASH_SOURCE[0]:-$CLAUDE_ENV_FILE}"
SCRIPT_DIR="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"
PROJECT_DIR="$(dirname "$(dirname "$SCRIPT_DIR")")"

if [[ -f "$PROJECT_DIR/.env" ]]; then
    set -a
    source "$PROJECT_DIR/.env"
    set +a

    # Parse DATABASE_URL (postgresql+asyncpg://user:pass@host:port/db)
    if [[ -n "$DATABASE_URL" ]]; then
        DB_URL_CLEAN="${DATABASE_URL#*://}"
        DB_USERPASS="${DB_URL_CLEAN%%@*}"
        DB_USER="${DB_USERPASS%%:*}"
        DB_PASSWORD="${DB_USERPASS#*:}"
        DB_HOSTPORT="${DB_URL_CLEAN#*@}"
        DB_HOSTPORT="${DB_HOSTPORT%%/*}"
        DB_HOST="${DB_HOSTPORT%%:*}"
        DB_PORT="${DB_HOSTPORT#*:}"
        DB_NAME="${DB_URL_CLEAN#*/}"

        export PGPASSWORD="$DB_PASSWORD"

        db() {
            psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" "$@"
        }
    fi
fi
