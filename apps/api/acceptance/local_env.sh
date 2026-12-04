# Source from Bash after starting the disposable Supabase stack.
verifret_stack_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)
verifret_stack_status=$("${VERIFRET_SUPABASE_CLI:-supabase}" --workdir "${VERIFRET_LOCAL_STACK:-$verifret_stack_root}" status -o env) || return 1
source /dev/stdin <<< "$verifret_stack_status"
unset verifret_stack_root verifret_stack_status

export VERIFRET_ACCEPTANCE_WEB="http://localhost:3000"
export VERIFRET_ACCEPTANCE_API="http://localhost:8000"
export VERIFRET_ACCEPTANCE_SUPABASE="${API_URL:-${SUPABASE_URL:-}}"
export VERIFRET_ACCEPTANCE_SUPABASE_KEY="${PUBLISHABLE_KEY:-${ANON_KEY:-}}"
export VERIFRET_ACCEPTANCE_SERVICE_KEY="${SERVICE_ROLE_KEY:-${SECRET_KEY:-}}"
export VERIFRET_ACCEPTANCE_POSTGRES="${DB_URL:-${POSTGRES_URL:-}}"

export IC_SUPABASE_URL="$VERIFRET_ACCEPTANCE_SUPABASE"
export IC_SUPABASE_PUBLISHABLE_KEY="$VERIFRET_ACCEPTANCE_SUPABASE_KEY"
export IC_DATABASE_URL="postgresql+psycopg://${VERIFRET_ACCEPTANCE_POSTGRES#*://}"
export IC_CORS_ORIGINS='["http://localhost:3000"]'
export NEXT_PUBLIC_SUPABASE_URL="$VERIFRET_ACCEPTANCE_SUPABASE"
export NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY="$VERIFRET_ACCEPTANCE_SUPABASE_KEY"
export NEXT_PUBLIC_VERIFRET_API_URL="$VERIFRET_ACCEPTANCE_API"
