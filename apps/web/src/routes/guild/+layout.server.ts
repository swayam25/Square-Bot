import { bot } from "#lib/server/bot.ts";
import { myGuilds } from "@square/api-client";
import { error, redirect } from "@sveltejs/kit";
import type { LayoutServerLoad } from "./$types";

export const load: LayoutServerLoad = async ({ locals }) => {
    if (!locals.session) redirect(303, "/login");

    const guilds = await myGuilds({ client: bot, headers: { "x-actor-id": locals.session.user.id } }).catch(() =>
        error(503, "Square is offline right now. Try again in a minute."),
    );

    return { guilds: guilds.toSorted((a, b) => a.name.localeCompare(b.name)) };
};
