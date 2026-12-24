# Workplace public API — SmartSearch 4.7

[Load documents into an existing Workspace](WORKPLACE_INGESTION.md) using Java, Python, TypeScript or curl. The walkthrough includes group, role and security-key examples.

Java, Python, TypeScript and REST use the same Gateway routes. Uploads require the
Workspace API release that supports `workspace_upload`. The examples target Java
`co.smartsearchai:smartsearch-ai:0.3.0` and Python `smartsearch-ai==4.7.1`.
Check package availability on
[Maven Central](https://repo.maven.apache.org/maven2/co/smartsearchai/smartsearch-ai/)
and [PyPI](https://pypi.org/project/smartsearch-ai/).

For complete setup, authentication and runnable Java/Python/REST programs, start with the
[Workplace quickstart](WORKPLACE_QUICKSTART.md).

## Routes and modes

All routes below are `POST /workspace/v1/workspaces/{workspaceId}/...` at the
API Gateway origin supplied by your administrator.

| Route / SDK method | Behavior | JSON | SSE |
|---|---|---|---|
| `search` | Forces `retrieval_only`, even if the body requests `answer` | Yes | No |
| `query` | Uses the requested mode; omitted mode defaults to `retrieval_only` | Yes | Yes |
| `chat` | Forces `answer`; returns a session for follow-up questions | Yes | Yes |

`query` can retrieve evidence without generating an answer. To generate an answer,
set `mode` to `answer`. A retrieval-only query still uses the agentic query route:
it requires its configured agent/model and agentic entitlement. For ordinary
retrieval without an active agent, use `search`. Workspace access and the Workspace
entitlement apply to all three routes; query/chat additionally use agentic gates.

## Authentication and access

Send `Authorization: Bearer <access-token>` obtained through the configured service
credentials or approved user delegation flow. The caller needs Workspace READ
permission, membership and access to the requested sources/documents. Canonical
Workplace queries in 4.7 require an authenticated user, service user or approved
delegated user identity. Legacy Workspace API keys do not supply that canonical
caller identity, even when they have matching operation scopes; use the supported
Bearer credentials above.
A load/ingestion key is not a search credential.

The server derives identity and document ACLs. Do not supply `user_context` fields
such as `tenant_id`, `groups`, `roles` or `security_keys`, or server-owned
`guardrail`/`source_context` fields. Query filters narrow permitted content; they
do not grant access. See the [administrator setup](../README.md#what-your-administrator-sets-up).

## Buffered requests

Use your actual Gateway origin, workspace ID and short-lived token. The placeholders
below are not credentials. `memory_mode: standard` disables long-term memory for
these examples; conversation continuation uses `session_id` separately. Request
`options.output: full` to inspect the answer, effective mode and sources shown here.

```bash
curl --fail-with-body --silent --show-error \
  "$SMARTSEARCH_API_BASE_URL/workspace/v1/workspaces/$SMARTSEARCH_WORKSPACE_ID/search" \
  -H "Authorization: Bearer $SMARTSEARCH_ACCESS_TOKEN" \
  -H 'Content-Type: application/json' -H 'Accept: application/json' \
  --data '{"query":"travel policy","memory_mode":"standard","options":{"output":"full","include_sources":true}}'
```

For `/query`, choose the body explicitly:

```json
{"query":"What is our travel policy?","mode":"answer","memory_mode":"standard","options":{"output":"full","include_sources":true}}
```

```json
{"query":"What is our travel policy?","mode":"retrieval_only","memory_mode":"standard","options":{"output":"full","include_sources":true}}
```

For `/chat`, send the first question without a session. Continue using the
`session_id` returned by that response, with the same authorized identity:

```json
{"query":"Who owns our travel policy?","memory_mode":"standard","options":{"output":"full","include_sources":true}}
```

```json
{"query":"When was it updated?","session_id":"returned-session-id","memory_mode":"standard","options":{"output":"full","include_sources":true}}
```

Read `status`, `run_id`, `mode` and `sources` from the response. Answer mode also
provides `answer` and `citations`; retrieval-only has no generated answer.
Read the returned session ID for chat. A successful HTTP exchange alone does not
prove the run completed successfully. Both SDKs preserve the response JSON.

Runnable counterparts: [REST retrieval](../examples/rest/workplace/retrieve_sources_only.sh),
[REST answer](../examples/rest/workplace/ask_a_question.sh),
[REST conversation](../examples/rest/workplace/chat_with_follow_up_questions.sh),
[Java answer](../examples/java/src/main/java/examples/workplace/AskAQuestion.java),
[Python answer](../examples/python/examples/workplace/ask_a_question.py).

## SDK mode selection

Java, using an already configured `client`:

```java
import co.smartsearchai.workplace.WorkspaceQueryRequest;

var request = WorkspaceQueryRequest.builder("What is our travel policy?")
    .mode(WorkspaceQueryRequest.Mode.ANSWER)
    .memoryMode(WorkspaceQueryRequest.MemoryMode.STANDARD)
    .build();
var result = client.workplace().query(workspaceId, request);
```

Python, using an already configured `client`:

```python
from smartsearch_ai import MemoryMode, Mode, WorkspaceQueryRequest

request = WorkspaceQueryRequest(
    query="What is our travel policy?",
    mode=Mode.ANSWER,
    memory_mode=MemoryMode.STANDARD,
)
result = client.workplace().query(workspace_id, request)
```

Omitting `mode` in either SDK means retrieval-only for `query`. Calling `chat` with
the same request forces answer mode on the server; calling `search` forces retrieval.

## Streaming

Use `/query` or `/chat`, `Accept: text/event-stream` and `options.stream: true`.
For curl, add `--no-buffer`. The SDK methods set the streaming header and option:
Java `streamQuery`/`streamChat`, Python `stream_query`/`stream_chat`.
Query mode selection remains unchanged while streaming.

```bash
curl --fail-with-body --silent --show-error --no-buffer \
  "$SMARTSEARCH_API_BASE_URL/workspace/v1/workspaces/$SMARTSEARCH_WORKSPACE_ID/query" \
  -H "Authorization: Bearer $SMARTSEARCH_ACCESS_TOKEN" \
  -H 'Content-Type: application/json' -H 'Accept: text/event-stream' \
  --data '{"query":"What is our travel policy?","mode":"answer","memory_mode":"standard","options":{"stream":true}}'
```

Consume events until a terminal completion/failure event; EOF alone is not success.
Pre-stream refusals can be HTTP errors with JSON bodies. Close SDK streams when
finished. Do not request `options.stream: true` with only `Accept: application/json`.

## Optional 4.7 request fields

These fields narrow or configure a request within existing Workspace policy.
They do not change route mode, authorization or licensing.

`search_strategy_config` accepts the following optional fields:

| Fields | Wire type |
|---|---|
| `enabled`, `freshness_boost_enabled`, `authority_boost_enabled` | Boolean |
| `query_expansion_enabled`, `coverage_selector_enabled` | Boolean |
| `max_variants`, `max_keyword_expansions` | Integer |
| `source_type_weights` | Object mapping nonblank source-type names to finite numbers |
| `fanout_compiler_version` | `workspace_typed_fanout_v1` or `workspace_typed_fanout_v2` |

Omit the configuration to use the agent/Workspace/default selection. Do not assume
every omitted field within a supplied configuration inherits individually.

```json
{
  "query":"travel policy",
  "search_strategy_config":{
    "query_expansion_enabled":false,
    "source_type_weights":{"document":1.0}
  }
}
```

For a Workspace configured as `CALLER_VECTORS`, `options.embedding` accepts only
`values`, `model_id`, `model_revision` and optional `shape`. Supply the configured
model ID; the revision must match the contract, including whether it is absent.
SDK models allow omitted claims because requirements depend on the Workspace;
omitting a claim required by its contract is rejected. Dimension and normalization
must also match that contract.
Values must be nonempty, finite and representable as float32. If supplied, shape
is a one-dimensional array such as `[3]`, matching the vector length.

```json
{
  "query":"travel policy",
  "options":{
    "embedding":{
      "model_id":"your-contract-model",
      "model_revision":"your-contract-revision",
      "shape":[3],
      "values":[0.1,0.2,0.3]
    }
  }
}
```

This vector illustrates the wire shape only. It is not a usable query vector for an
arbitrary Workspace. Managed-embedding and lexical-only workspaces reject caller
vectors. The server owns `target_field`, `metric`, `normalization` and internal
`query_embedding`; callers must not send them.

The SDKs expose these blocks as typed request fields. Java:

```java
import co.smartsearchai.workplace.QueryEmbedding;
import co.smartsearchai.workplace.SearchStrategyConfig;
import co.smartsearchai.workplace.WorkspaceQueryRequest;
import java.util.List;

var request = WorkspaceQueryRequest.builder("travel policy")
    .searchStrategyConfig(SearchStrategyConfig.builder()
        .queryExpansionEnabled(false).build())
    .options(WorkspaceQueryRequest.Options.builder().embedding(
        new QueryEmbedding("your-contract-model", "your-contract-revision",
            List.of(3), List.of(0.1f, 0.2f, 0.3f))))
    .build();
```

Python:

```python
from smartsearch_ai import QueryEmbedding, QueryOptions, SearchStrategyConfig, WorkspaceQueryRequest

request = WorkspaceQueryRequest(
    query="travel policy",
    search_strategy_config=SearchStrategyConfig(query_expansion_enabled=False),
    options=QueryOptions(embedding=QueryEmbedding(
        model_id="your-contract-model", model_revision="your-contract-revision",
        shape=[3], values=[0.1, 0.2, 0.3],
    )),
)
```

Replace the illustrative model claims/vector with actual compatible output before sending.
For managed or lexical-only workspaces, omit the `embedding` option entirely.

## Qualification boundary

This guide is based on the 4.7 source contract and offline SDK/API regression tests.
It does not establish that a particular deployment has the required models,
entitlements, membership or working retrieval data. Verify those through the
configured public Gateway with an authorized request and a denied-access case.
No public Workspace Swagger URL is promised: a generic Gateway `/v3/api-docs`
request does not identify the Workspace service's schema.
