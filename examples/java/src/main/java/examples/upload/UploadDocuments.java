package examples.upload;

import co.smartsearchai.workplace.WorkspaceUploader;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

/** Run from examples/java with a dedicated key for an existing test source. */
public final class UploadDocuments {
    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return value;
    }

    private static List<Map<String, Object>> sample(String sourceId) throws IOException {
        String tenantId = required("SMARTSEARCH_TENANT_ID");
        String owner = required("SMARTSEARCH_DOCUMENT_OWNER");
        var mapper = new ObjectMapper();
        var file = Path.of("../upload/documents.json").toFile();
        var documents = mapper.readTree(file).required("documents");
        for (var item : documents) {
            var document = (ObjectNode) item;
            document.put("tenant_id", tenantId);
            document.putArray("owners").add(owner);
            for (var relationship : document.path("relationships")) {
                var target = (ObjectNode) relationship.required("target");
                target.put("source_id", sourceId);
            }
        }
        return mapper.convertValue(documents, new TypeReference<>() {});
    }

    public static void main(String[] args) throws IOException {
        String sourceId = required("SMARTSEARCH_SOURCE_ID");
        var documents = sample(sourceId);
        try (var uploader = new WorkspaceUploader(
                required("SMARTSEARCH_API_BASE_URL"),
                required("SMARTSEARCH_WORKSPACE_ID"),
                sourceId,
                required("SMARTSEARCH_INGESTION_KEY"))) {
            var receipt = uploader.uploadDocuments(documents);
            int accepted = receipt.getBody().required("accepted_count").intValue();
            if (accepted != documents.size()) {
                throw new IllegalStateException("Check the batch before attempting another upload");
            }
            System.out.println("Accepted " + accepted + " documents");
        }
    }
}
