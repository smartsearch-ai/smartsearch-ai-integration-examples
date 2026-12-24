# Workplace quickstart: Java, Python and REST

[Load documents into an existing Workspace](WORKPLACE_INGESTION.md) using Java, Python, TypeScript or curl. The walkthrough includes group, role and security-key examples.

Run a complete flow with one authorized service identity: retrieve sources, generate an
answer, start a chat and continue it with the returned session ID. Each program includes
client setup, authentication, requests, response handling and cleanup. Choose one language;
you do not need the other example projects or their helper classes.

| Example | Requirements | Target dependency |
|---|---|---|
| [Java program](../examples/workplace-quickstart/java/src/main/java/SmartSearchExample.java) and [Maven project](../examples/workplace-quickstart/java/pom.xml) | Java 21+, Maven 3.9+ | [`co.smartsearchai:smartsearch-ai:0.3.0`](https://repo.maven.apache.org/maven2/co/smartsearchai/smartsearch-ai/) |
| [Python program](../examples/workplace-quickstart/python/example.py) and [requirements](../examples/workplace-quickstart/python/requirements.txt) | Python 3.10+ | [`smartsearch-ai==4.7.1`](https://pypi.org/project/smartsearch-ai/) |
| [Complete REST script](../examples/workplace-quickstart/rest/example.sh) | Bash 3.2+, curl 7.76+, jq 1.6+ | None |

These client versions target SmartSearch platform 4.7.0. Check the registries for availability before running.

## 1. Prepare access and searchable data

Ask your SmartSearch administrator for an existing Workspace and an authorized service
account. The account must be active, unexpired, in the correct tenant, assigned Workspace
READ access/membership and permitted to read the source documents. A successful OAuth token
response alone does not prove those permissions. On current Dev47, service accounts require
a finite future expiry; use the owner-approved lifetime and replace expired test credentials.

Use a Workspace whose ingestion completed and whose documents are query-ready. For managed
embeddings, wait for processing/indexing to finish without failed documents. `query` and
`chat` also need an active answering agent, a usable model/provider configuration and the
applicable agentic entitlement. These examples explicitly select that agent. An account
with only a load/ingestion key cannot run these queries. Legacy Workspace API keys do not
supply the canonical caller identity required by the 4.7 query routes.

All three programs use service credentials to obtain a Bearer token through OAuth
`client_credentials`. For per-user access, use the separately configured delegation flow in
the [existing learning path](../README.md#learning-path). Never send caller-controlled tenant,
group, role or security-key fields to grant yourself access.

The prompts refer to a vacation policy. Replace the four question strings with questions
about documents your Workspace actually contains. Successful requests with no matching
evidence do not demonstrate an answering agent is ready.

## 2. Configure your environment

Clone the public examples, then run the following in **Bash** from its root. Replace every
placeholder with values supplied by your administrator. Use your deployment's generic base
URLs; the auth base URL ends before `/realms/...` (retain any administrator-provided prefix).

```bash
git clone https://github.com/smartsearch-ai/smartsearch-ai-integration-examples.git
cd smartsearch-ai-integration-examples
bash

export SMARTSEARCH_API_BASE_URL='https://api.example.com'
export SMARTSEARCH_ADMIN_BASE_URL='https://admin.example.com'
export SMARTSEARCH_AUTH_BASE_URL='https://auth.example.com'
export SMARTSEARCH_REALM='your-realm'
export SMARTSEARCH_CLIENT_ID='svc-your-service-id'
export SMARTSEARCH_WORKSPACE_ID='your-workspace-id'
export SMARTSEARCH_AGENT_ID='your-agent-id'
read -r -s -p 'Client secret: ' SMARTSEARCH_CLIENT_SECRET
printf '\n'
export SMARTSEARCH_CLIENT_SECRET
```

The secret is read without echoing it or placing its value in shell history. Keep it on your
backend, never in browser code or Git. Python and REST can also prompt if the secret variable
is absent. These standalone programs read exported variables; they do not load `.env`
automatically. Variable names match the repository's [environment template](../.env.example).

The SDKs acquire and refresh access tokens. REST obtains one short-lived token for this
four-request demonstration; rerun it if that token expires. The REST script removes its
protected temporary credential files when it exits. All programs use bounded request
timeouts, validate `status: COMPLETED`, and stop on an unsuccessful response.

## 3. Run a complete example

Run these commands from the repository root. Each link above contains the **entire program**;
there are no omitted connection helpers or prerequisite code fragments.

### Java

Maven downloads the published SDK from Maven Central using the included complete POM.
Check that `java -version` and `mvn -version` both select Java 21 or newer.

```bash
mvn -f examples/workplace-quickstart/java/pom.xml compile exec:java
```

The program uses `SmartSearchAi.builder().serviceKey(...)` and closes its client with
try-with-resources. It prints search sources, the query answer, the first chat answer and
the follow-up answer with their sources.

### Python

Create an isolated environment and install the pinned public package:

```bash
python3 -m venv examples/workplace-quickstart/python/.venv
examples/workplace-quickstart/python/.venv/bin/python -m pip install \
  -r examples/workplace-quickstart/python/requirements.txt
examples/workplace-quickstart/python/.venv/bin/python \
  examples/workplace-quickstart/python/example.py
```

The complete script uses the SDK context manager to close its client. It performs the same
four operations and prints the same kinds of results as Java.

### REST / curl

```bash
bash examples/workplace-quickstart/rest/example.sh
```

The script URL-encodes the client-credentials form, obtains an access token, constructs JSON
with `jq` and sends four requests. It keeps the secret and token out of curl's command-line
arguments. `jq` checks application completion as well as the returned chat session.

These programs intentionally print authorized answer/source content. Run them in a terminal
where that content may be shown. Remove the exported secret when finished:

```bash
unset SMARTSEARCH_CLIENT_SECRET
```

## 4. Understand the requests

Every operation below is a public Gateway request under
`/workspace/v1/workspaces/{workspaceId}`. SDK method names correspond to the final route.

| Step | Route / method | Effective mode | What the program reads |
|---|---|---|---|
| Retrieve documents | `POST /search` / `search(...)` | Always `retrieval_only` | `sources`; no generated answer |
| Generate an answer | `POST /query` / `query(...)` with explicit `answer` | `answer` | `answer`, `sources`, completion status |
| Start a conversation | `POST /chat` / `chat(...)` | Always `answer` | Answer, sources and `session_id` |
| Follow up | `POST /chat` / `chat(...)` with the returned session | Always `answer` | Answer, sources and the same session |

**`query(...)` defaults to `retrieval_only`.** Java selects `Mode.ANSWER`, Python selects
`Mode.ANSWER`, and REST sends `"mode": "answer"`. Calling `query` does not implicitly request
an answer. `search` overrides an answer request to retrieval; `chat` overrides retrieval to
answer. Use the same authorized identity for both conversation turns.

Each example requests `options.output: full`, `include_sources: true` and
`memory_mode: standard`. Standard mode disables long-term agentic memory; the returned chat
`session_id` separately links conversation turns. Session IDs do not grant document access.

This quickstart uses buffered JSON responses. For SSE, filters, source restrictions and the
optional 4.7 strategy/vector fields, see the [public API contract](WORKPLACE_API_4.7.md).
Streaming clients must consume a valid `run.completed` event; HTTP 200 or EOF alone is not
success. Runnable streaming examples are already in the
[Java](../examples/java/README.md), [Python](../examples/python/README.md) and
[REST](../examples/rest/README.md) learning paths.

## Troubleshooting

| Result | Check |
|---|---|
| Missing environment variable | Export the exact variable named in the error; do not leave placeholder IDs |
| Token acquisition fails | Auth URL, realm and service ID/secret |
| Token succeeds but query returns 401/403 | Service-account expiry/status, canonical identity, membership and source/document access |
| Completed search has no sources | Known text from accessible, query-ready documents; correct Workspace and filters |
| Query/chat fails | Agent ID, active agent/model/provider, readiness, entitlement and request timeout |
| Chat has no session or changes session | Treat the run as incomplete; retain the returned session only after successful completion |

Do not retry by disabling access controls or switching to a backing project's Core search
route. Fix the account, readiness or agent configuration for the public Workplace API.

## Offline verification for maintainers

The test fixture uses only loopback HTTP and synthetic credentials. Install the pinned Python
package above, then compile Java and write its dependency classpath:

```bash
mvn -f examples/workplace-quickstart/java/pom.xml compile \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath \
  -Dmdep.outputFile=target/quickstart-classpath.txt
examples/workplace-quickstart/python/.venv/bin/python -m unittest discover \
  -s examples/workplace-quickstart/tests -v
```

The tests execute all three complete programs, verify token/request encoding and session
reuse, and reject HTTP-success responses with failed runs or missing/changed chat sessions.
They do not call your deployment or use your configured service credentials.
