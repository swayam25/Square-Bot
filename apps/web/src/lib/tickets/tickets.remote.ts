import { forGuild } from "#lib/server/bot.ts";
import { command, query, requested } from "$app/server";
import * as sdk from "@square/api-client";
import { z } from "zod";

const snowflake = z.string().regex(/^\d{17,20}$/);
const ticket = z.object({ guild: snowflake, number: z.int().min(1).max(10_000_000) });
const path = ({ guild, number }: z.infer<typeof ticket>) => ({ ...forGuild(guild), path: { guild_id: guild, number } });

export const ticketList = query(
    z.object({
        guild: snowflake,
        status: z.enum(["open", "closed", "deleted", "all"]),
        q: z.string().max(100),
        order: z.enum(["asc", "desc"]),
        page: z.int().min(1).max(100_000),
    }),
    ({ guild, q, ...params }) => sdk.listTickets({ ...forGuild(guild), query: { ...params, ...(q.trim() && { q: q.trim() }) } }),
);

export const ticketDetail = query(ticket, (args) => sdk.getTicket(path(args)));
// Each action answers the client's `.updates(listQuery)` with that list, so the page needs no second round trip
async function withList<T>(result: Promise<T>) {
    const done = await result;
    await requested(ticketList, 1).refreshAll();
    return done;
}

export const closeTicket = command(ticket, (args) => withList(sdk.closeTicket(path(args))));
export const reopenTicket = command(ticket, (args) => withList(sdk.reopenTicket(path(args))));
export const deleteTicket = command(ticket, (args) => withList(sdk.deleteTicket(path(args))));
export const purgeTicket = command(ticket, (args) => withList(sdk.purgeTicket(path(args))));
export const purgeDeletedTickets = command(snowflake, (guild) => withList(sdk.purgeDeletedTickets(forGuild(guild))));
export const ticketTranscript = query(ticket, (args) => sdk.ticketTranscript(path(args)));
