"""Send the sample once to a preconfigured Workspace source."""

import json
import os
import sys
from pathlib import Path

from smartsearch_ai import SmartSearchError, WorkspaceUploader


def required(name: str) -> str:
    value = os.environ.get("SMARTSEARCH_" + name, "")
    if not value.strip():
        raise ValueError("Missing upload settings")
    return value


def main() -> int:
    source_id = required("SOURCE_ID")
    tenant_id = required("TENANT_ID")
    owner = required("DOCUMENT_OWNER")
    fixture = Path(__file__).resolve().parents[1] / "documents.json"
    documents = json.loads(fixture.read_text(encoding="utf-8"))["documents"]
    for document in documents:
        document["tenant_id"] = tenant_id
        document["owners"] = [owner]
        for relationship in document.get("relationships", []):
            relationship["target"]["source_id"] = source_id

    with WorkspaceUploader(
        api_url=required("API_BASE_URL"),
        workspace_id=required("WORKSPACE_ID"),
        source_id=source_id,
        ingestion_key=required("INGESTION_KEY"),
    ) as uploader:
        receipt = uploader.upload_documents(documents)

    accepted = receipt.body["accepted_count"]
    if (
        receipt.status_code != 200
        or type(accepted) is not int
        or accepted != len(documents)
    ):
        raise ValueError("Incomplete acceptance")
    return accepted


if __name__ == "__main__":
    try:
        count = main()
    except (OSError, ValueError, KeyError, TypeError, SmartSearchError) as failure:
        if isinstance(failure, SmartSearchError) and failure.code == "CRAWLER_MANAGED_SOURCE":
            sys.exit(
                "A crawler manages this source. Ask the Workspace owner for a separate upload source and key."
            )
        sys.exit("Upload failed. Check the destination, key and batch before retrying.")
    print(f"Accepted {count} documents")
