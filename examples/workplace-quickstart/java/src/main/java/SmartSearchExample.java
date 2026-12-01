import co.smartsearchai.SmartSearchAi;
import co.smartsearchai.workplace.WorkspaceClientException;
import co.smartsearchai.workplace.WorkspaceQueryRequest;
import co.smartsearchai.workplace.WorkspaceResult;
import com.fasterxml.jackson.databind.JsonNode;
import java.time.Duration;

public class SmartSearchExample {
    public static void main(String[] args) {
        String workspaceId = env("SMARTSEARCH_WORKSPACE_ID");
        String agentId = env("SMARTSEARCH_AGENT_ID");

        // The SDK obtains and refreshes OAuth tokens using client credentials.
        try (SmartSearchAi client = SmartSearchAi.builder()
                .apiUrl(env("SMARTSEARCH_API_BASE_URL"))
                .adminUrl(env("SMARTSEARCH_ADMIN_BASE_URL"))
                .authUrl(env("SMARTSEARCH_AUTH_BASE_URL"))
                .realm(env("SMARTSEARCH_REALM"))
                .serviceKey(env("SMARTSEARCH_CLIENT_ID"), env("SMARTSEARCH_CLIENT_SECRET"))
                .connectTimeout(Duration.ofSeconds(10))
                .readTimeout(Duration.ofSeconds(120))
                .build()) {

            // 1. Search: retrieve documents and sources without an answer.
            JsonNode search = completed(client.workplace().search(workspaceId,
                    request("What is our vacation policy?", agentId)
                            .mode(WorkspaceQueryRequest.Mode.RETRIEVAL_ONLY)
                            .build()));
            System.out.println("Search sources: " + search.path("sources").toPrettyString());

            // 2. Query: explicitly select answer mode.
            JsonNode answer = completed(client.workplace().query(workspaceId,
                    request("Summarize our vacation policy.", agentId)
                            .mode(WorkspaceQueryRequest.Mode.ANSWER)
                            .build()));
            printAnswer("Query", answer);

            // 3. Chat: start a conversation and retain its returned session ID.
            JsonNode chat = completed(client.workplace().chat(workspaceId,
                    request("How do I request vacation?", agentId).build()));
            printAnswer("Chat", chat);
            String sessionId = chat.path("session_id").asText("");
            if (sessionId.isBlank()) {
                throw new IllegalStateException("Chat returned no session_id");
            }

            // 4. Continue the same conversation.
            JsonNode followup = completed(client.workplace().chat(workspaceId,
                    request("Who needs to approve that request?", agentId)
                            .sessionId(sessionId)
                            .build()));
            if (!sessionId.equals(followup.path("session_id").asText())) {
                throw new IllegalStateException("Chat did not retain session_id");
            }
            printAnswer("Follow-up", followup);
        } catch (WorkspaceClientException e) {
            System.err.printf("SmartSearch request failed: HTTP %d, code=%s, requestId=%s%n",
                    e.getStatusCode(), e.getCode(), e.getRequestId());
            System.exit(1);
        }
    }

    private static WorkspaceQueryRequest.Builder request(String text, String agentId) {
        return WorkspaceQueryRequest.builder(text)
                .agentId(agentId)
                .memoryMode(WorkspaceQueryRequest.MemoryMode.STANDARD)
                .options(WorkspaceQueryRequest.Options.builder()
                        .output(WorkspaceQueryRequest.Output.FULL)
                        .includeSources(true));
    }

    private static JsonNode completed(WorkspaceResult result) {
        JsonNode body = result.getBody();
        if (body == null || !"COMPLETED".equals(body.path("status").asText()) || body.hasNonNull("error")) {
            throw new IllegalStateException("Run did not complete successfully");
        }
        return body;
    }

    private static void printAnswer(String label, JsonNode body) {
        System.out.println(label + ": " + body.path("answer").asText());
        System.out.println("Sources: " + body.path("sources").toPrettyString());
    }

    private static String env(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing environment variable: " + name);
        }
        return value;
    }
}
