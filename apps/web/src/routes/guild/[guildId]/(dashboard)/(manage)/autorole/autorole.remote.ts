import { forGuild } from "#lib/server/bot.ts";
import { command, query } from "$app/server";
import * as sdk from "@square/api-client";
import * as schema from "@square/api-client/zod";
import { z } from "zod";

const snowflake = z.string().regex(/^\d{17,20}$/);

export const autorole = query(snowflake, (guild) => sdk.getAutorole(forGuild(guild)));

export const updateAutorole = command(schema.autorolePatchSchema.extend({ guild: snowflake }), async ({ guild, ...body }) => {
    autorole(guild).set(await sdk.updateAutorole({ ...forGuild(guild), body }));
});

// Runs from a confirm dialog, so it returns the result instead of setting the query (see ResetButton)
export const resetAutorole = command(snowflake, (guild) => sdk.resetAutorole(forGuild(guild)));
