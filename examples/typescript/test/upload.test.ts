import assert from "node:assert/strict";
import test from "node:test";
import { WorkspaceUploader } from "../src/upload/uploader.js";

const workspace = "00000000-0000-4000-8000-000000000001";
const source = "00000000-0000-4000-8000-000000000002";
const origin = "https://api.example.com";
const key = "synthetic-key";

test("the uploader requires a trusted origin, canonical IDs and raw key", () => {
  for (const invalid of [
    "http://api.example.com",
    "https://user@api.example.com",
    origin + "/path",
    origin + "?query",
    origin + "#fragment",
  ]) {
    assert.throws(() => new WorkspaceUploader(invalid, workspace, source, key));
  }
  assert.throws(() => new WorkspaceUploader(origin, "../x", source, key));
  assert.throws(() => new WorkspaceUploader(origin, workspace, "../x", key));
  assert.throws(
    () => new WorkspaceUploader(origin, workspace, source, "ApiKey " + key),
  );
});

test("no network request for empty batches or empty documents", async () => {
  const uploader = new WorkspaceUploader(origin, workspace, source, key);
  await assert.rejects(uploader.uploadDocuments([]), /nonempty/);
  await assert.rejects(uploader.uploadDocuments([{}]), /Empty document/);
});
