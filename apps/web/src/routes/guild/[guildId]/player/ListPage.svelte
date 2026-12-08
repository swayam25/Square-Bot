<script lang="ts">
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import { plural } from "#lib/format.ts";
    import * as music from "#lib/music/music.remote.ts";
    import type { CatalogAlbumPage, CatalogPlaylistPage } from "@square/api-client";
    import type { BrowsePage, Sender } from "./browse.svelte.ts";
    import CatalogHeader from "./CatalogHeader.svelte";
    import SongList from "./SongList.svelte";
    import TrackSkeleton from "./TrackSkeleton.svelte";

    let {
        guild,
        page,
        sender,
        cutLock,
        queueLock,
        onopen,
    }: {
        guild: string;
        page: BrowsePage & { kind: "album" | "playlist" };
        sender: Sender;
        cutLock: string | null;
        queueLock: string | null;
        onopen: (page: BrowsePage) => void;
    } = $props();

    const pageQuery = $derived(page.kind === "album" ? music.catalogAlbum({ guild, id: page.id }) : music.catalogPlaylist({ guild, id: page.id }));
    const found = $derived(pageQuery.current);
    const album = $derived(found && "album" in found ? (found as CatalogAlbumPage) : null);
    const list = $derived(found && "playlist" in found ? (found as CatalogPlaylistPage) : null);

    const total = $derived(album ? album.trackCount : (list?.playlist.trackCount ?? found?.tracks.length ?? 0));
    const meta = $derived.by(() => {
        if (!found) return null;
        const parts = [album?.album.year, list?.playlist.author, total ? plural(total, "song") : null, found.duration];
        return parts.filter((part): part is string => !!part);
    });
    const byline = $derived(
        (album?.album.artists ?? []).map((artist) => ({
            name: artist.name,
            open: artist.id ? () => onopen({ kind: "artist", id: artist.id, title: artist.name, artworkUrl: null }) : undefined,
        })),
    );
    // The bot's PLAYLIST_LIMIT: a shorter list is the whole thing, minus songs YouTube Music can't play
    const PAGE_LIMIT = 100;
    const cut = $derived(!!found && found.tracks.length >= PAGE_LIMIT && total > found.tracks.length);
    const playUrl = $derived(album ? album.album.playUrl : (list?.playlist.playUrl ?? null));
</script>

<section aria-labelledby="browse-page-title" class="flex flex-col gap-4">
    <CatalogHeader
        key="{page.kind}:{page.id}"
        eyebrow={album ? album.album.kind : page.kind === "album" ? "Album" : "Playlist"}
        title={album?.album.title ?? list?.playlist.title ?? page.title}
        artworkUrl={album?.album.artworkUrl ?? list?.playlist.artworkUrl ?? page.artworkUrl}
        {byline}
        {meta}
        description={found?.description}
        {playUrl}
        {sender}
        {cutLock}
        {queueLock}
    />
    {#if pageQuery.error && !found}
        <EmptyState
            tone="danger"
            compact
            title="Couldn't load this {page.kind}"
            text={pageQuery.error.message ?? "Square didn't answer. Try again in a moment."}
            retry={() => pageQuery.refresh()}
        />
    {:else if !found}
        <TrackSkeleton label="Loading the songs" end={["time", "add"]} numbered />
    {:else if !found.tracks.length}
        <p class="px-2 text-sm text-gray-400">This {page.kind} has no songs that can play.</p>
    {:else}
        <SongList songs={found.tracks} {sender} {cutLock} {queueLock} numbered />
        {#if cut && playUrl}
            <p class="px-2 text-sm text-gray-400">
                Showing the first {found.tracks.length} of {total}. Play and Add all load more of them.
            </p>
        {/if}
    {/if}
</section>
