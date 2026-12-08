import { building } from "$app/env";
import { REDIS_URL } from "$app/env/private";
import { createClient } from "@redis/client";

let connected = false;

export const redis = createClient({
    url: REDIS_URL,
    disableOfflineQueue: true,
    // A silent Redis never answers, so the socket drops after 5s idle. The ping keeps a healthy idle connection alive.
    pingInterval: 2_000,
    socket: {
        socketTimeout: 5_000,
        reconnectStrategy: (retries, cause) => (connected ? Math.min(retries * 100, 3_000) : cause),
    },
}).on("error", (err) => console.error("Redis error:", err));

// Builds load this module to analyse routes, with no Redis around
if (!building) {
    await redis.connect();
    connected = true;
}

// An open socket keeps Node alive, so a SIGTERM would otherwise wait for the shutdown timeout
process.once("sveltekit:shutdown", () => redis.close());
