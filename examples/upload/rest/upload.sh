#!/usr/bin/env bash
# Upload a single sample batch using Bash 3.2+, Python 3, curl and jq.
set +x
set -euo pipefail
umask 077

fail_upload() {
  printf '%s\n' 'Upload failed. Check the destination, key and batch before retrying.' >&2
  exit 1
}

fixture="$(dirname "$0")/../documents.json"
workdir=$(mktemp -d)
trap 'rm -rf "$workdir"' EXIT

# Validate before sending. Only the Gateway origin and canonical UUIDs enter the URL.
destination=$(python3 - <<'PY'
import os
import sys
import uuid
from urllib.parse import urlsplit


def setting(name):
    value = os.environ.get("SMARTSEARCH_" + name, "")
    if not value.strip():
        sys.exit(1)
    return value


def identifier(name):
    value = setting(name)
    if str(uuid.UUID(value)) != value:
        sys.exit(1)
    return value


try:
    key = setting("INGESTION_KEY")
    origin = setting("API_BASE_URL").rstrip("/")
    for value in (key, origin):
        if any(ord(char) < 33 or ord(char) > 126 for char in value):
            sys.exit(1)

    parts = urlsplit(origin)
    if not parts.hostname or parts.path or any(char in origin for char in "@?#\\"):
        sys.exit(1)
    if parts.port == 0:
        sys.exit(1)
    if parts.scheme != "https":
        if parts.scheme != "http" or parts.hostname not in ("localhost", "127.0.0.1", "::1"):
            sys.exit(1)

    workspace = identifier("WORKSPACE_ID")
    source = identifier("SOURCE_ID")
    setting("TENANT_ID")
    setting("DOCUMENT_OWNER")
    print(f"{origin}/workspace/v1/workspaces/{workspace}/data-sources/{source}/documents:bulk")
except ValueError:
    sys.exit(1)
PY
) || fail_upload

# Keep the credential off the command line and out of the temporary files.
upload_key=$SMARTSEARCH_INGESTION_KEY
unset SMARTSEARCH_INGESTION_KEY
jq -e '
  .documents |= map(
    .tenant_id = env.SMARTSEARCH_TENANT_ID |
    .owners = [env.SMARTSEARCH_DOCUMENT_OWNER] |
    (.relationships[]?.target.source_id) = env.SMARTSEARCH_SOURCE_ID
  )
' "$fixture" > "$workdir/batch.json" 2>/dev/null || fail_upload
count=$(jq -er '.documents | length | select(. > 0)' "$workdir/batch.json") || fail_upload

# Disable curlrc so local settings cannot enable redirects, retries or request traces.
status=$(printf 'Authorization: ApiKey %s\n' "$upload_key" |
  curl --disable --silent --globoff --request POST \
    --connect-timeout 5 --max-time 60 \
    --header @- --header 'Content-Type: application/json' --header 'Accept: application/json' \
    --data-binary "@$workdir/batch.json" --output "$workdir/receipt.json" \
    --write-out '%{http_code}' "$destination") || fail_upload
unset upload_key
# Never echo response text. It may contain credentials or document content.
if [[ "$status" == 403 ]] && jq -e '
  .error.code == "CRAWLER_MANAGED_SOURCE" or .error.code == "CRAWLER_OUTPUT_OWNED"
' "$workdir/receipt.json" >/dev/null 2>&1; then
  printf '%s\n' 'A crawler manages this source. Ask the Workspace owner for a separate upload source and key.' >&2
  exit 1
fi
[[ "$status" == 200 ]] || fail_upload

# Reject fractional, string and boolean counts even if they coerce to the expected number.
python3 - "$count" "$workdir/receipt.json" <<'PY' || fail_upload
import json
import sys

try:
    with open(sys.argv[2], encoding="utf-8") as stream:
        count = json.load(stream)["accepted_count"]
    if type(count) is not int or count != int(sys.argv[1]):
        sys.exit(1)
except (KeyError, TypeError, ValueError, OSError):
    sys.exit(1)
PY
printf 'Accepted %s documents\n' "$count"
