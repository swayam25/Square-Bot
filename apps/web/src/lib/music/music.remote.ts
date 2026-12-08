import { SEARCH_KINDS } from "#lib/music/catalog.ts";
import { actor, bot, read, refused } from "#lib/server/bot.ts";
import { watch, watchStatus } from "#lib/server/live.ts";
import { command, query } from "$app/server";
import * as sdk from "@square/api-client";
import * as schema from "@square/api-client/zod";
import { z } from "zod";

const guildId = z.string().regex(/^\d{17,20}$/);
const forGuild = z.object({ guild: guildId });

export const livePlayer = query.live(guildId, (guild) => watch(guild, actor(), "player"));

export const liveQueue = query.live(guildId, (guild) => watch(guild, actor(), "queue"));

export const queuePage = query(
    forGuild.extend({
        offset: z.number().int().min(0),
        limit: z.number().int().min(1).max(100).optional(),
        q: z.string().min(1).max(200).optional(),
        requester: guildId.optional(),
    }),
    ({ guild, ...query }) => read(sdk.musicQueuePage({ client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() }, query })),
);

export const queueRequesters = query(forGuild.extend({ q: z.string().min(1).max(100).optional() }), ({ guild, ...query }) =>
    read(sdk.musicQueueRequesters({ client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() }, query })),
);

export const liveHistory = query.live(guildId, (guild) => watch(guild, actor(), "history"));

export const liveStatus = query.live(() => {
    actor();
    return watchStatus();
});

type Base = { client: typeof bot; path: { guild_id: string }; headers: { "x-actor-id": string } };
type Result = { data?: sdk.Done; error?: unknown; response?: Response; request?: Request };

function control<Input extends z.ZodObject<{ guild: typeof guildId }>>(
    input: Input,
    send: (body: Omit<z.infer<Input>, "guild">, base: Base) => Promise<Result>,
) {
    return command(input, async (args) => {
        const { guild, ...body } = args as z.output<Input>;
        const result = await send(body, { client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() } });
        if (result.data) return { message: result.data.message, note: result.data.note ?? null };
        refused(result);
    });
}

export const eqPresets = query(guildId, (guild) =>
    read(sdk.eqPresets({ client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() } })),
);

export const searchMusic = query(
    forGuild.extend({ query: z.string().min(1).max(500), source: schema.zSearchMusicQuery.shape.source }),
    ({ guild, query, source }) =>
        read(sdk.searchMusic({ client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() }, query: { q: query, source } })),
);

// `track` only keys the cache, so every song gets its own read
export const musicSuggestions = query(forGuild.extend({ track: z.string().min(1) }), ({ guild }) =>
    read(sdk.musicSuggestions({ client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() } })),
);

const catalogId = z.string().regex(/^[\w-]{8,64}$/);

export const catalogSearch = query(
    forGuild.extend({ q: z.string().trim().min(1).max(200), type: z.enum(SEARCH_KINDS).optional() }),
    ({ guild, ...query }) => read(sdk.catalogSearch({ client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() }, query })),
);

export const catalogArtist = query(forGuild.extend({ id: catalogId }), ({ guild, id }) =>
    read(sdk.catalogArtist({ client: bot, path: { guild_id: guild, artist_id: id }, headers: { "x-actor-id": actor() } })),
);

export const catalogAlbum = query(forGuild.extend({ id: catalogId }), ({ guild, id }) =>
    read(sdk.catalogAlbum({ client: bot, path: { guild_id: guild, album_id: id }, headers: { "x-actor-id": actor() } })),
);

export const catalogPlaylist = query(forGuild.extend({ id: catalogId }), ({ guild, id }) =>
    read(sdk.catalogPlaylist({ client: bot, path: { guild_id: guild, playlist_id: id }, headers: { "x-actor-id": actor() } })),
);

export const catalogExplore = query(guildId, (guild) =>
    read(sdk.catalogExplore({ client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() } })),
);

export const catalogCharts = query(forGuild.extend({ region: z.string().regex(/^[A-Z]{2}$/) }), ({ guild, region }) =>
    read(sdk.catalogCharts({ client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() }, query: { region } })),
);

export const catalogFeatured = query(forGuild.extend({ mood: z.string().trim().min(1).max(100) }), ({ guild, mood }) =>
    read(sdk.catalogFeatured({ client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() }, query: { mood } })),
);

// `track` only keys the cache, so a new song reads the counts again
export const serverSongs = query(forGuild.extend({ track: z.string() }), ({ guild }) =>
    read(sdk.serverSongs({ client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() } })),
);

// Keyed by the playing song too, so the player stopping reads it again
export const savedQueue = query(forGuild.extend({ track: z.string() }), ({ guild }) =>
    read(sdk.savedQueue({ client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() } })),
);

// Keyed by when the songs were saved too, so a newer save never reuses an older one's pages
export const savedQueueTracks = query(
    forGuild.extend({ offset: z.number().int().min(0).max(100), limit: z.number().int().min(1).max(50), savedAt: z.number().int() }),
    ({ guild, offset, limit }) =>
        read(sdk.savedQueueTracks({ client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() }, query: { offset, limit } })),
);

export const voiceStats = query(guildId, (guild) =>
    read(sdk.voiceStats({ client: bot, path: { guild_id: guild }, headers: { "x-actor-id": actor() } })),
);

export const playQuery = control(schema.zPlayQuery.extend(forGuild.shape), (body, base) => sdk.playQuery({ ...base, body }));
export const replayTrack = control(schema.zReplay.extend(forGuild.shape), (body, base) => sdk.replayTrack({ ...base, body }));

export const setPaused = control(schema.zPaused.extend(forGuild.shape), (body, base) => sdk.pausePlayer({ ...base, body }));
export const stopPlayer = control(forGuild, (_, base) => sdk.stopPlayer(base));
export const skipTrack = control(forGuild, (_, base) => sdk.skipTrack(base));
export const previousTrack = control(forGuild, (_, base) => sdk.previousTrack(base));
export const seekTrack = control(schema.zSeek.extend(forGuild.shape), (body, base) => sdk.seekTrack({ ...base, body }));
export const setVolume = control(schema.zVolume.extend(forGuild.shape), (body, base) => sdk.setVolume({ ...base, body }));
export const setLoop = control(schema.zLoopMode.extend(forGuild.shape), (body, base) => sdk.setLoop({ ...base, body }));
export const setShuffle = control(schema.zToggle.extend(forGuild.shape), (body, base) => sdk.setShuffle({ ...base, body }));
export const setAutoplay = control(schema.zToggle.extend(forGuild.shape), (body, base) => sdk.setAutoplay({ ...base, body }));
export const setEq = control(schema.zEqToggle.extend(forGuild.shape), (body, base) => sdk.setEq({ ...base, body }));
export const resetEq = control(forGuild, (_, base) => sdk.resetEq(base));

export const jumpToTrack = control(schema.zQueuedTrack.extend(forGuild.shape), (body, base) => sdk.jumpToTrack({ ...base, body }));
export const playAutoplayPick = control(schema.zQueuedTrack.extend(forGuild.shape), (body, base) => sdk.playAutoplayPick({ ...base, body }));
export const queueAutoplayPick = control(schema.zQueuedTrack.extend(forGuild.shape), (body, base) => sdk.queueAutoplayPick({ ...base, body }));
export const refreshAutoplay = control(forGuild, (_, base) => sdk.refreshAutoplay(base));
export const removeTrack = control(schema.zQueuedTrack.extend(forGuild.shape), (body, base) => sdk.removeTrack({ ...base, body }));
export const moveTrack = control(schema.zQueueMove.extend(forGuild.shape), (body, base) => sdk.moveTrack({ ...base, body }));
export const clearQueue = control(forGuild, (_, base) => sdk.clearQueue(base));
export const reverseQueue = control(forGuild, (_, base) => sdk.reverseQueue(base));
export const sortQueue = control(forGuild, (_, base) => sdk.sortQueue(base));
export const dedupeQueue = control(forGuild, (_, base) => sdk.dedupeQueue(base));
export const resumeSavedQueue = control(forGuild, (_, base) => sdk.resumeSavedQueue(base));
export const clearSavedQueue = control(forGuild, (_, base) => sdk.clearSavedQueue(base));
export const removeRequesterTracks = control(schema.zRequester.extend(forGuild.shape), (body, base) => sdk.removeRequesterTracks({ ...base, body }));
