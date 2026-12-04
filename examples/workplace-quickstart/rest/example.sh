#!/usr/bin/env bash
# Complete buffered Workplace flow. Requires Bash 3.2+, curl 7.76+ and jq 1.6+.
set -euo pipefail
umask 077

: "${SMARTSEARCH_API_BASE_URL:?Set SMARTSEARCH_API_BASE_URL}"
: "${SMARTSEARCH_AUTH_BASE_URL:?Set SMARTSEARCH_AUTH_BASE_URL}"
: "${SMARTSEARCH_REALM:?Set SMARTSEARCH_REALM}"
: "${SMARTSEARCH_CLIENT_ID:?Set SMARTSEARCH_CLIENT_ID}"
: "${SMARTSEARCH_WORKSPACE_ID:?Set SMARTSEARCH_WORKSPACE_ID}"
: "${SMARTSEARCH_AGENT_ID:?Set SMARTSEARCH_AGENT_ID}"

# Match the SDK transport policy: HTTPS, with HTTP permitted for loopback tests.
for url in "$SMARTSEARCH_API_BASE_URL" "$SMARTSEARCH_AUTH_BASE_URL"; do
  case "$url" in
    https://*|http://127.0.0.1:*|http://localhost:*) ;;
    *) printf 'Use HTTPS for API and auth URLs.\n' >&2; exit 1 ;;
  esac
done

if [[ -z "${SMARTSEARCH_CLIENT_SECRET:-}" ]]; then
  read -r -s -p 'Client secret: ' SMARTSEARCH_CLIENT_SECRET
  printf '\n' >&2
fi
: "${SMARTSEARCH_CLIENT_SECRET:?A client secret is required}"

# Protected temporary files keep the secret/token out of curl's command arguments.
SDK_QUICKSTART_TMP=$(mktemp -d)
trap 'rm -rf "$SDK_QUICKSTART_TMP"; unset ACCESS_TOKEN SMARTSEARCH_CLIENT_SECRET' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
printf '%s' "$SMARTSEARCH_CLIENT_SECRET" > "$SDK_QUICKSTART_TMP/client-secret"
unset SMARTSEARCH_CLIENT_SECRET
REALM_PATH=$(jq -nr --arg value "$SMARTSEARCH_REALM" '$value | @uri')
WORKSPACE_PATH=$(jq -nr --arg value "$SMARTSEARCH_WORKSPACE_ID" '$value | @uri')

# 1. Authenticate. --disable must be curl's first option: ignore personal curlrc files.
TOKEN_RESPONSE=$(curl --disable --silent --show-error --fail-with-body \
  --connect-timeout 10 --max-time 30 --request POST \
  "${SMARTSEARCH_AUTH_BASE_URL%/}/realms/${REALM_PATH}/protocol/openid-connect/token" \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'grant_type=client_credentials' \
  --data-urlencode "client_id=${SMARTSEARCH_CLIENT_ID}" \
  --data-urlencode "client_secret@$SDK_QUICKSTART_TMP/client-secret")
ACCESS_TOKEN=$(jq -er '.access_token | select(type == "string" and length > 0)' <<< "$TOKEN_RESPONSE")
printf 'Authorization: Bearer %s\n' "$ACCESS_TOKEN" > "$SDK_QUICKSTART_TMP/auth-header"
unset TOKEN_RESPONSE ACCESS_TOKEN
rm "$SDK_QUICKSTART_TMP/client-secret"
BASE="${SMARTSEARCH_API_BASE_URL%/}/workspace/v1/workspaces/${WORKSPACE_PATH}"

# jq safely encodes question text, identifiers and the optional conversation session.
payload() {
  jq -n --arg query "$1" --arg mode "$2" --arg agent "$SMARTSEARCH_AGENT_ID" \
    --arg session "${3:-}" \
    '{query: $query, mode: $mode, agent_id: $agent, memory_mode: "standard",
      options: {output: "full", include_sources: true}}
     + (if $session == "" then {} else {session_id: $session} end)'
}

# HTTP success alone is insufficient: require a completed application response.
post() {
  local response
  response=$(curl --disable --silent --show-error --fail-with-body \
    --connect-timeout 10 --max-time 120 --request POST "$BASE/$1" \
    --header "@$SDK_QUICKSTART_TMP/auth-header" \
    --header 'Content-Type: application/json' --header 'Accept: application/json' \
    --data-binary @-) || return $?
  if ! jq -e 'type == "object" and .status == "COMPLETED" and .error == null' \
      <<< "$response" >/dev/null; then
    printf 'Run did not complete successfully.\n' >&2
    return 1
  fi
  printf '%s\n' "$response"
}

# 2. Search: retrieval only; no generated answer.
SEARCH_RESPONSE=$(payload 'What is our vacation policy?' retrieval_only | post search)
printf '\nSearch:\n'
jq '{status, mode, sources}' <<< "$SEARCH_RESPONSE"

# 3. Query: explicitly request answer mode.
QUERY_RESPONSE=$(payload 'Summarize our vacation policy.' answer | post query)
printf '\nQuery answer:\n'
jq '{status, mode, answer, sources}' <<< "$QUERY_RESPONSE"

# 4. Chat: start a conversation and keep the returned session.
CHAT_RESPONSE=$(payload 'How do I request vacation?' answer | post chat)
printf '\nChat:\n'
jq '{status, mode, answer, sources, session_id}' <<< "$CHAT_RESPONSE"
SESSION_ID=$(jq -er '.session_id | select(type == "string" and test("\\S"))' <<< "$CHAT_RESPONSE")

# 5. Follow-up: reuse the same identity and session on /chat.
FOLLOWUP_RESPONSE=$(payload 'Who needs to approve that request?' answer "$SESSION_ID" | post chat)
if ! jq -e --arg session "$SESSION_ID" '.session_id == $session' <<< "$FOLLOWUP_RESPONSE" >/dev/null; then
  printf 'Chat did not retain session_id.\n' >&2
  exit 1
fi
printf '\nFollow-up:\n'
jq '{status, mode, answer, sources, session_id}' <<< "$FOLLOWUP_RESPONSE"
