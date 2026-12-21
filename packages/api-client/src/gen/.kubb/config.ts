import type { ClientConfig } from "./core.ts";
import { serializeHeaders } from "./serializers/headers.ts";
import { serializePath } from "./serializers/path.ts";
import { serializeStyledQuery } from "./serializers/queryStyles.ts";

/**
 * The config `client.ts` starts with: what this spec needs from the runtime.
 */
export const defaultConfig: ClientConfig = { serializer: { query: serializeStyledQuery, path: serializePath, header: serializeHeaders } };
