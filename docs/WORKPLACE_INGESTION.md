# Load documents into an existing Workspace

This 4.7 walkthrough inserts a refund policy and its parent handbook into one test source. It uses the `workspace_document_v1` mapping. The [same two documents](../examples/upload/documents.json) run through Java, Python, TypeScript and curl.

## Prepare a destination

1. Ask the Workspace owner for an active Workspace and a dedicated pushed-document source using the default mapping and managed or keyword processing. Use a test source with document security enabled. Confirm that the two sample document IDs and example access labels are safe to use there.
2. Have the owner issue a **new** key with just `workspace_upload`, one source ID and no project IDs. The server must support this scope. A legacy `workspace_ingest` key can also delete and reprocess content, so keep it out of this uploader. Reissue keys created before the scope was supported.
3. Run the example on a trusted backend. Inject the raw key from a secret manager. Never embed it in browser code, logs, command-line arguments or source control. Use a separate key per integration so the owner can revoke access independently.

The key permits bulk **upserts**. Reusing a document ID can change its text and permissions. The key cannot create or configure Workspaces, sources or agents, search, read job status, delete documents or reprocess them. Crawler destinations and sources with crawler-managed permissions use their own delivery process. A relationship or native ID conveys no crawler authority.

### Issue the key in Admin

Sign in as a Workspace owner with edit permission. Choose the starting point for this publisher.

- **Workspace** — Open the Workspace, choose **Keys**, then find **Document keys**. Enter a key name and select a source. Leave **Upload documents** selected.
- **Service account** — In **User Management**, edit an active service account. Under **Workspace source access**, select a Workspace where the account is an active member. Choose the source under **Document uploads**. The key uses the account's saved expiration. Disabling the account or rotating its OAuth secret leaves the upload key active. Revoke it separately in **Workspace → Keys**.

For an ordinary upload source, select **Create document key**. If a crawler manages the source, review the proposed name and select **Create upload source and key**. Admin creates a separate source in the same Workspace and binds the key to that new source. The crawler keeps its original source, documents and permissions.

Copy the new source ID and one-time secret together. Reuse that pair on each upload. If the source was created but key issuance failed, select the new source and retry only the key step after checking the key list.

If the source changes ownership later, HTTP 403 with `CRAWLER_MANAGED_SOURCE` or `CRAWLER_OUTPUT_OWNED` means the batch cannot go there. Stop and obtain a separate destination. The examples never retry or provision resources.

### Retry a batch or publish a revision

Retry an interrupted upload with the same payload. Workspace can return the original processing job for an identical batch. Replaying an old batch after a later edit can leave the newer edit in place, even when the old batch reports a successful receipt.

For a real change, including a permission change, keep the document ID stable and send the new revision with its actual `updated_at` timestamp. Check the resulting document visibility with a separate authorized search identity.

## Run one example

Export these settings in your shell. The programs read the process environment. Use the same test identity across languages.

| Variable | Value |
|---|---|
| `SMARTSEARCH_API_BASE_URL` | HTTPS gateway origin without a path, e.g. `https://api.example.com` |
| `SMARTSEARCH_WORKSPACE_ID` | Existing Workspace UUID, lowercase |
| `SMARTSEARCH_SOURCE_ID` | Existing source UUID, lowercase |
| `SMARTSEARCH_TENANT_ID` | Tenant ID of that Workspace |
| `SMARTSEARCH_DOCUMENT_OWNER` | Authorized reader's canonical SmartSearch principal ID |
| `SMARTSEARCH_INGESTION_KEY` | Raw secret with no header prefix |

From the examples repository root, choose **one** command. The Java and Python programs require the indicated SDK builds. Check the registries for availability or install the reviewed local builds first.

| Program | Requirements | Command |
|---|---|---|
| [Java](../examples/java/src/main/java/examples/upload/UploadDocuments.java) | Java 21+, Maven 3.9+, `co.smartsearchai:smartsearch-ai:0.3.0` | `(cd examples/java && ./run.sh UploadDocuments)` |
| [Python](../examples/upload/python/upload.py) | Python 3.10+ and `smartsearch-ai==4.7.1` | `python3 examples/upload/python/upload.py` |
| [TypeScript](../examples/typescript/src/upload/upload.ts) | Node.js 22.9+ and npm | `(cd examples/typescript && npm ci && npm run build && node dist/src/upload/upload.js)` |
| [REST](../examples/upload/rest/upload.sh) | Bash 3.2+, curl 7.76+, jq 1.6+, Python 3 | `bash examples/upload/rest/upload.sh` |

Expect `Accepted 2 documents`. The TypeScript example uses a [server-side fetch helper](../examples/typescript/src/upload/uploader.ts). No separate npm SDK is required. Java's launcher also reads the repository's local `.env` when present. Check any saved destination before running.

## Map the document

Send a JSON object containing a nonempty `documents` array. To adapt an example, change the access arrays in the shared sample file and keep the same field names. Each example fills in `TENANT_ID`, `PRINCIPAL_ID` and the relationship target's `SOURCE_ID` in the shared file. These substitutions are for the sample only. In real integrations, keep each record's own permissions.

```http
POST /workspace/v1/workspaces/{workspace_id}/data-sources/{source_id}/documents:bulk
Authorization: ApiKey <raw ingestion key>
Content-Type: application/json
Accept: application/json
```

| Standard fields | How to populate them |
|---|---|
| `document_id`, `source_type` | Stable ID for updates and the configured source type. A source label does not launch a crawler. |
| `title`, `content`, `source_url`, `updated_at` | Supply the text itself, original URL and ISO 8601 modification time. The service does not fetch the URL. |
| `tenant_id`, `owners`, `groups`, `roles`, `security_keys` | Use the destination tenant and four access arrays, including empty arrays where intended. |
| `source_native_id`, `relationships` | Optional original item ID and typed links to other items. |
| `author`, `published_at`, `snippet`, `metadata` | Optional provenance, summary and structured attributes. |

The Workspace sets the document's `workspace_id` and `source_id`. Omit internal fields, visibility flags, index names, crawler proofs and processing state. Keep the existing processing profile. Managed sources handle chunking and embedding. Keyword sources remain keyword-only. The sample sends whole documents. Custom mappings and caller-vector sources require their own document contract. Caller-vector chunks additionally require `chunk_id`, `parent_document_id`, `chunk_index` and `embedding_vector`.

The refund policy links to the handbook's native identifier. `target.source_id` identifies the source of the referenced item. `target.native_id` matches that item's `source_native_id`. Neither a tenant ID nor a Workspace ID belongs in the target.

```json
{
  "source_native_id": "refunds-001",
  "relationships": [
    {
      "type": "contained_in",
      "target": {"source_id": "SOURCE_ID", "native_id": "handbook"}
    }
  ]
}
```

Supported types are `references`, `contained_in`, `replies_to`, `discussed_in` and `related_to`. A relationship does not grant access to the target.

## Set document access when inserting

The following fragments come from the two runnable documents. Supply access values already assigned to readers on the source. These fields label the document. They do not create groups or assign user privileges. `roles` contains source grant labels. `security_keys` contains access labels, never the secret used to authorize the upload.

### Refund policy · group or role

```json
{
  "owners": ["PRINCIPAL_ID"],
  "groups": ["demo-support"],
  "roles": ["demo-refund-reviewer"],
  "security_keys": []
}
```

An authorized Workspace reader who owns the document, belongs to `demo-support` **or** has the `demo-refund-reviewer` role can match this policy. There is no additional security-key requirement.

### Handbook · group or role plus a key

```json
{
  "owners": ["PRINCIPAL_ID"],
  "groups": ["demo-supervisors"],
  "roles": ["demo-policy-editor"],
  "security_keys": ["demo-handbook-read", "demo-audit-read"]
}
```

A matching owner, group or role is still required. The reader must **also** have at least one listed security key. This includes the document owner. Confirm the reader's actual grants with the administrator before testing.

| Ordinary reader on this secured source | Refund policy | Handbook |
|---|---|---|
| Member of `demo-support` only | Allow | Deny |
| Role `demo-refund-reviewer` only | Allow | Deny |
| Member of `demo-supervisors` without a key | Deny | Deny |
| Member of `demo-supervisors` with `demo-handbook-read` | Deny | Allow |
| Role `demo-policy-editor` with `demo-audit-read` | Deny | Allow |
| `demo-audit-read` alone | Deny | Deny |
| Listed document owner without a key | Allow | Deny |

The table assumes the correct tenant, Workspace and source access, no other grants, and no administrative bypass. Use regular reader accounts for these checks.

## Verify processing

1. Check HTTP 200 and compare `accepted_count` with the number sent. Keep `batch_id` and `processing_job_id` when returned.
2. Allow time for indexing. An accepted batch can still be queued. Ask the owner to inspect processing if a document does not appear.
3. Use a separate authorized identity and the [search quickstart](WORKPLACE_QUICKSTART.md) to search for each title. Check the listed allow and deny cases. Document permissions come from the stored access lists and the reader's grants. Do not pass grants in the query.

| Result | What to check |
|---|---|
| 400 | Required fields, timestamps, access lists, relationship targets and the source mapping |
| 401 | Key value, expiration or revocation |
| 403 | Scope, Workspace and source assignment, or crawler ownership |
| Timeout, incomplete receipt or interrupted connection | Confirm whether the previous write was accepted before resending. These programs never automatically replay a batch. |


## Check all examples offline

With the target Java and Python SDKs installed, run from the repository root. These checks use a loopback server and synthetic credentials. They compare the requests and test refusals, redirects and incomplete receipts.

```bash
(cd examples/java && mvn compile dependency:build-classpath -Dmdep.outputFile=target/example-classpath.txt)
(cd examples/typescript && npm ci && npm run build)
python3 -m unittest discover -s examples/upload/tests
```
