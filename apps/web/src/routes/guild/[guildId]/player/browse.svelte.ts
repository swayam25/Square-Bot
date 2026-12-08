import { plural } from "#lib/format.ts";
import * as music from "#lib/music/music.remote.ts";
import type { CatalogAlbum, CatalogArtist, CatalogPlaylist } from "@square/api-client";
import { SvelteSet } from "svelte/reactivity";
import { control } from "./player.ts";

// Suggestions can name an artist without an ID, so its page looks the name up first
export type BrowsePage =
    | { kind: "artist"; id: string | null; title: string; artworkUrl: string | null }
    | { kind: "album"; id: string; title: string; artworkUrl: string | null }
    | { kind: "playlist"; id: string; title: string; artworkUrl: string | null }
    | { kind: "mood"; id: string; title: string; artworkUrl: null }
    | { kind: "saved"; id: "saved"; title: string; artworkUrl: null };

export const artistPage = (artist: CatalogArtist): BrowsePage => ({
    kind: "artist",
    id: artist.id,
    title: artist.name,
    artworkUrl: artist.artworkUrl,
});
export const albumPage = (album: CatalogAlbum): BrowsePage => ({ kind: "album", id: album.id, title: album.title, artworkUrl: album.artworkUrl });
export const playlistPage = (list: CatalogPlaylist): BrowsePage => ({
    kind: "playlist",
    id: list.id,
    title: list.title,
    artworkUrl: list.artworkUrl,
});

const names = (refs: { name: string }[]) => refs.map((ref) => ref.name).join(", ");

export function albumLine(album: CatalogAlbum) {
    return [album.kind, names(album.artists), album.year].filter(Boolean).join(" · ");
}

export function playlistLine(list: CatalogPlaylist) {
    return [list.author, list.trackCount ? plural(list.trackCount, "song") : null].filter(Boolean).join(" · ") || "Playlist";
}

export const savedPage: BrowsePage = { kind: "saved", id: "saved", title: "Saved songs", artworkUrl: null };

export const moodPage = (mood: string): BrowsePage => ({ kind: "mood", id: mood, title: mood, artworkUrl: null });

export class BrowseNav {
    stack = $state<BrowsePage[]>([]);
    current = $derived(this.stack.at(-1) ?? null);
    opens = $state(0);
    revealed = 0;

    open(page: BrowsePage) {
        this.opens++;
        const top = this.current;
        if (top?.kind === page.kind && top.id === page.id && top.title === page.title) return;
        this.stack.push(page);
    }

    back() {
        this.stack.pop();
    }

    home() {
        this.stack = [];
    }
}

// Every Play and Add button on the Browse pages, so one list's busy spinner never shows on another
export class Sender {
    #busy = new SvelteSet<string>();
    #guild: () => string;

    constructor(guild: () => string) {
        this.#guild = guild;
    }

    busy(key: string, now: boolean) {
        return this.#busy.has(`${now ? "play" : "add"}:${key}`);
    }

    async send(key: string, query: string | null, now: boolean) {
        const id = `${now ? "play" : "add"}:${key}`;
        if (!query || this.#busy.has(id)) return false;
        this.#busy.add(id);
        const ok = await control(music.playQuery({ guild: this.#guild(), query, now }), { announce: true });
        this.#busy.delete(id);
        return ok;
    }
}
