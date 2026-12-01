import json
import os
import sys
from getpass import getpass

from smartsearch_ai import (
    SmartSearchAi, WorkspaceQueryRequest, QueryOptions,
    Mode, Output, MemoryMode,
)
from smartsearch_ai.errors import SmartSearchError


def env(name: str) -> str:
    value = os.environ.get(name)
    if not value or not value.strip():
        raise ValueError(f"Missing environment variable: {name}")
    return value


def request(text: str, agent_id: str, *, mode=Mode.RETRIEVAL_ONLY,
            session_id: str | None = None) -> WorkspaceQueryRequest:
    return WorkspaceQueryRequest(
        query=text,
        agent_id=agent_id,
        mode=mode,
        session_id=session_id,
        memory_mode=MemoryMode.STANDARD,
        options=QueryOptions(output=Output.FULL, include_sources=True),
    )


def completed(response) -> dict:
    body = response.body
    if not isinstance(body, dict) or body.get("status") != "COMPLETED" or body.get("error"):
        raise RuntimeError("Run did not complete successfully")
    return body


def print_answer(label: str, body: dict) -> None:
    print(f"{label}: {body.get('answer', '')}")
    print("Sources:", json.dumps(body.get("sources", []), indent=2))


def main() -> None:
    workspace_id = env("SMARTSEARCH_WORKSPACE_ID")
    agent_id = env("SMARTSEARCH_AGENT_ID")
    secret = os.environ.get("SMARTSEARCH_CLIENT_SECRET") or getpass("Client secret: ")

    # The SDK obtains and refreshes OAuth tokens using client credentials.
    with SmartSearchAi(
        api_url=env("SMARTSEARCH_API_BASE_URL"),
        admin_url=env("SMARTSEARCH_ADMIN_BASE_URL"),
        auth_url=env("SMARTSEARCH_AUTH_BASE_URL"),
        realm=env("SMARTSEARCH_REALM"),
        client_id=env("SMARTSEARCH_CLIENT_ID"),
        client_secret=secret,
        connect_timeout=10,
        read_timeout=120,
    ) as client:
        workplace = client.workplace()

        # 1. Search: retrieve documents/sources without generating an answer.
        search = completed(workplace.search(
            workspace_id,
            request("What is our vacation policy?", agent_id),
        ))
        print("Search sources:", json.dumps(search.get("sources", []), indent=2))

        # 2. Query: explicitly request answer mode.
        answer = completed(workplace.query(
            workspace_id,
            request("Summarize our vacation policy.", agent_id, mode=Mode.ANSWER),
        ))
        print_answer("Query", answer)

        # 3. Chat: start a conversation. The chat route uses answer mode.
        chat = completed(workplace.chat(
            workspace_id,
            request("How do I request vacation?", agent_id, mode=Mode.ANSWER),
        ))
        print_answer("Chat", chat)
        session_id = chat.get("session_id")
        if not isinstance(session_id, str) or not session_id.strip():
            raise RuntimeError("Chat returned no session_id")

        # 4. Follow-up: reuse the returned session ID.
        followup = completed(workplace.chat(
            workspace_id,
            request("Who needs to approve that request?", agent_id,
                    mode=Mode.ANSWER, session_id=session_id),
        ))
        if followup.get("session_id") != session_id:
            raise RuntimeError("Chat did not retain session_id")
        print_answer("Follow-up", followup)


if __name__ == "__main__":
    try:
        main()
    except SmartSearchError as exc:
        print(f"SmartSearch request failed: HTTP {exc.status_code}, "
              f"code={exc.code}, request_id={exc.request_id}", file=sys.stderr)
        sys.exit(1)
