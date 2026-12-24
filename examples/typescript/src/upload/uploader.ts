import { object, type ObjectBody } from "../contracts.js";

const canonicalId =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;

function gatewayOrigin(value: string): string {
  const url = new URL(value);
  const localTest =
    url.protocol === "http:" &&
    ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
  const originOnly = value === url.origin || value === url.origin + "/";
  if (
    !originOnly ||
    (!localTest && url.protocol !== "https:") ||
    url.port === "0"
  ) {
    throw new Error("Use an HTTPS gateway origin or HTTP loopback for tests");
  }
  return url.origin;
}

export class CrawlerManagedSourceError extends Error {
  constructor() {
    super(
      "A crawler manages this source. Ask the Workspace owner for a separate upload source and key.",
    );
  }
}

async function crawlerManaged(response: Response): Promise<boolean> {
  // Only recognize known ownership codes. Error bodies can echo credentials.
  try {
    const body = object(await response.json());
    const code = object(body.error).code;
    return code === "CRAWLER_MANAGED_SOURCE" || code === "CRAWLER_OUTPUT_OWNED";
  } catch {
    return false;
  }
}

/** This Node.js helper binds one key to one destination. Never put it in a browser bundle. */
export class WorkspaceUploader {
  readonly #url: string;
  readonly #key: string;

  constructor(
    origin: string,
    workspaceId: string,
    sourceId: string,
    key: string,
  ) {
    if (!canonicalId.test(workspaceId) || !canonicalId.test(sourceId)) {
      throw new Error("Provide lowercase Workspace and source UUIDs");
    }
    if (!/^[!-~]+$/.test(key)) {
      throw new Error("Provide a raw ingestion key");
    }
    this.#url =
      gatewayOrigin(origin) +
      "/workspace/v1/workspaces/" +
      workspaceId +
      "/data-sources/" +
      sourceId +
      "/documents:bulk";
    this.#key = key;
  }

  async uploadDocuments(documents: ObjectBody[]): Promise<ObjectBody> {
    if (!Array.isArray(documents) || documents.length === 0) {
      throw new Error("Provide a nonempty document list");
    }
    for (const document of documents) {
      if (Object.keys(object(document)).length === 0) {
        throw new Error("Empty document");
      }
    }
    const response = await fetch(this.#url, {
      method: "POST",
      headers: {
        Authorization: "ApiKey " + this.#key,
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ documents }),
      redirect: "manual",
      signal: AbortSignal.timeout(60000),
    });
    if (response.status !== 200) {
      if (response.status === 403 && (await crawlerManaged(response))) {
        throw new CrawlerManagedSourceError();
      }
      if (!response.bodyUsed) {
        await response.body?.cancel();
      }
      throw new Error("Upload failed with HTTP " + response.status);
    }
    let receipt: ObjectBody;
    try {
      receipt = object(await response.json());
    } catch {
      throw new Error("Invalid upload receipt");
    }
    const count = receipt.accepted_count;
    if (
      typeof count !== "number" ||
      !Number.isSafeInteger(count) ||
      count < 0
    ) {
      throw new Error("Invalid accepted_count");
    }
    return receipt;
  }
}
