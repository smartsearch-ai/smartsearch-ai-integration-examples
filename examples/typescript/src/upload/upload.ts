import { readFile } from "node:fs/promises";
import { require as setting } from "../common.js";
import { object, type ObjectBody } from "../contracts.js";
import { CrawlerManagedSourceError, WorkspaceUploader } from "./uploader.js";

async function sample(sourceId: string): Promise<ObjectBody[]> {
  const path = new URL("../../../../upload/documents.json", import.meta.url);
  const payload = object(JSON.parse(await readFile(path, "utf8")));
  if (!Array.isArray(payload.documents)) {
    throw new Error("Missing sample documents");
  }
  const documents = payload.documents.map(object);
  for (const document of documents) {
    document.tenant_id = setting("SMARTSEARCH_TENANT_ID");
    document.owners = [setting("SMARTSEARCH_DOCUMENT_OWNER")];
    if (Array.isArray(document.relationships)) {
      for (const edge of document.relationships) {
        object(object(edge).target).source_id = sourceId;
      }
    }
  }
  return documents;
}

async function main(): Promise<void> {
  const sourceId = setting("SMARTSEARCH_SOURCE_ID");
  const uploader = new WorkspaceUploader(
    setting("SMARTSEARCH_API_BASE_URL"),
    setting("SMARTSEARCH_WORKSPACE_ID"),
    sourceId,
    setting("SMARTSEARCH_INGESTION_KEY"),
  );
  const documents = await sample(sourceId);
  const receipt = await uploader.uploadDocuments(documents);
  if (receipt.accepted_count !== documents.length) {
    throw new Error("Incomplete upload");
  }
  console.log("Accepted " + documents.length + " documents");
}

main().catch((error: unknown) => {
  process.exitCode = 1;
  if (error instanceof CrawlerManagedSourceError) {
    console.error(error.message);
    return;
  }
  console.error(
    "Upload failed. Check settings and batch status before retrying.",
  );
});
