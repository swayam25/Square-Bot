import { BOT_API_SECRET, BOT_API_URL } from "$app/env/private";
import { getRequestEvent } from "$app/server";
import { createClient, ResponseError } from "@square/api-client";
import { problemSchema } from "@square/api-client/zod";
import { error } from "@sveltejs/kit";

export const bot = createClient({ baseURL: BOT_API_URL, auth: BOT_API_SECRET });

const QUICK = 5_000;
const PATIENT = 30_000;
const PLAYLIST = 90_000;

const SLOW_READS = ["/transcript"];
const PLAYLIST_LOADS = ["/music/search", "/music/play"];

bot.interceptors.request.use((request, call) => {
    // Long file streams outlast any fixed timeout, so `streamFile` times only the wait for headers
    if (call?.parseAs === "stream") return;
    const ends = (path: string) => call?.url?.endsWith(path);
    const deadline = PLAYLIST_LOADS.some(ends) ? PLAYLIST : request.method === "GET" && !SLOW_READS.some(ends) ? QUICK : PATIENT;
    const timeout = AbortSignal.timeout(deadline);
    request.signal = request.signal ? AbortSignal.any([request.signal, timeout]) : timeout;
});

bot.interceptors.error.use((failure, call) => {
    if (ResponseError.is(failure)) refused(failure.status, failure.data);
    if (failure.name !== "TimeoutError") error(503, FALLBACK[503]);
    if (call?.method === "GET") error(504, "Square is taking too long to answer. Try again in a moment.");
    error(504, "Square is taking longer than usual. This may still go through, so check before trying again.");
});

export function actor() {
    const { session } = getRequestEvent().locals;
    if (!session) error(401, "Log in first");
    return session.user.id;
}

export function forGuild(guild: string) {
    return { client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() } };
}

// Only refusals (409, 422) and outages (503) carry wording meant for people; the rest is framework text
const FALLBACK: Record<number, string> = {
    400: "That didn't go through. Refresh the page and try again.",
    403: "You don't have access to that anymore.",
    404: "Square isn't in this server anymore.",
    503: "Square is offline right now.",
};

export function refused(status: number, body: unknown): never {
    const problem = problemSchema.safeParse(body);
    const ours = problem.success && (status === 409 || status === 422 || status === 503);
    error(status, ours ? problem.data.detail : (FALLBACK[status] ?? "Square couldn't do that. Try again."));
}
