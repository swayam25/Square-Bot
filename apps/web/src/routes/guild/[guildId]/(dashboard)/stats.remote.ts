import { forGuild } from "#lib/server/bot.ts";
import { query } from "$app/server";
import * as sdk from "@square/api-client";
import { z } from "zod";

const guildId = z.string().regex(/^\d{17,20}$/);

export const memberJoins = query(guildId, (guild) => sdk.memberJoins(forGuild(guild)));
export const serverStats = query(guildId, (guild) => sdk.serverStats(forGuild(guild)));
export const activity = query(guildId, (guild) => sdk.activity(forGuild(guild)));
