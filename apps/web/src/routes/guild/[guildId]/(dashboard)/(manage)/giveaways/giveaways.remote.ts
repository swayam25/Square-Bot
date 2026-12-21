import { forGuild } from "#lib/server/bot.ts";
import { command, query, requested } from "$app/server";
import * as sdk from "@square/api-client";
import * as schema from "@square/api-client/zod";
import { z } from "zod";

const snowflake = z.string().regex(/^\d{17,20}$/);
const MAX_ID = 2_147_483_647;
const one = z.object({ guild: snowflake, id: z.int().min(1).max(MAX_ID) });
const path = ({ guild, id }: z.infer<typeof one>) => ({ ...forGuild(guild), path: { guild_id: guild, giveaway_id: id } });

export const giveawayList = query(
    z.object({
        guild: snowflake,
        status: z.enum(["scheduled", "running", "ended", "all"]),
        q: z.string().max(100),
        page: z.int().min(1).max(100_000),
    }),
    ({ guild, q, ...params }) => sdk.listGiveaways({ ...forGuild(guild), query: { ...params, ...(q.trim() && { q: q.trim() }) } }),
);

export const giveaway = query(one, (args) => sdk.getGiveaway(path(args)));

export const entrantList = query(
    one.extend({
        q: z.string().max(100),
        sort: z.enum(["entered", "entries"]),
        order: z.enum(["asc", "desc"]),
        page: z.int().min(1).max(100_000),
    }),
    ({ guild, id, q, ...params }) => sdk.listEntrants({ ...path({ guild, id }), query: { ...params, ...(q.trim() && { q: q.trim() }) } }),
);

async function refreshed<T>(result: Promise<T>) {
    const done = await result;
    await Promise.all([requested(giveawayList, 4).refreshAll(), requested(giveaway, 1).refreshAll(), requested(entrantList, 1).refreshAll()]);
    return done;
}

export const createGiveaway = command(schema.giveawayCreateSchema.extend({ guild: snowflake }), ({ guild, ...body }) =>
    sdk.createGiveaway({ ...forGuild(guild), body }),
);

export const updateGiveaway = command(one.extend({ changes: schema.giveawayPatchSchema }), ({ changes, ...args }) =>
    sdk.updateGiveaway({ ...path(args), body: changes }),
);

export const startGiveaway = command(one, (args) => refreshed(sdk.startGiveaway(path(args))));
export const endGiveaway = command(one, (args) => refreshed(sdk.endGiveaway(path(args))));
export const rerollGiveaway = command(one.extend({ userIds: z.array(snowflake).max(50).nullable() }), ({ userIds, ...args }) =>
    refreshed(sdk.rerollGiveaway({ ...path(args), body: { userIds } })),
);
export const deleteGiveaway = command(one, (args) => refreshed(sdk.deleteGiveaway(path(args))));

export const setEntrantBonus = command(one.extend(schema.entrantBonusSchema.shape), ({ userIds, bonus, ...args }) =>
    refreshed(sdk.setEntrantBonus({ ...path(args), body: { userIds, bonus } })),
);
export const removeEntrants = command(one.extend(schema.entrantRemoveSchema.shape), ({ userIds, ...args }) =>
    refreshed(sdk.removeEntrants({ ...path(args), body: { userIds } })),
);
