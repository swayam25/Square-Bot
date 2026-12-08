<script lang="ts">
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import ScrollRow from "#lib/components/ui/ScrollRow.svelte";
    import { now } from "#lib/discord/now.svelte.ts";
    import { plural, relative } from "#lib/format.ts";
    import * as music from "#lib/music/music.remote.ts";
    import type { Track } from "@square/api-client";
    import MaterialSymbolsHistoryRounded from "~icons/material-symbols/history-rounded";
    import MaterialSymbolsLocalFireDepartmentRounded from "~icons/material-symbols/local-fire-department-rounded";
    import { savedPage, type BrowsePage, type Sender } from "./browse.svelte.ts";
    import ChartsShelf from "./ChartsShelf.svelte";
    import ExploreShelves from "./ExploreShelves.svelte";
    import LikeThis from "./LikeThis.svelte";
    import PickUp from "./PickUp.svelte";
    import { type Access } from "./player.ts";
    import Shelf from "./Shelf.svelte";
    import ShelfSkeleton from "./ShelfSkeleton.svelte";
    import SongCard from "./SongCard.svelte";
    import SongList from "./SongList.svelte";

    let {
        guild,
        track,
        access,
        sender,
        playLock,
        onopen,
    }: {
        guild: string;
        track: Track | null | undefined;
        access: Access;
        sender: Sender;
        playLock: string | null;
        onopen: (page: BrowsePage) => void;
    } = $props();

    const POPULAR_SHOWN = 10;

    // Keyed by the song playing, so a new song brings the counts and the saved songs up to date
    const key = $derived(track?.identifier ?? "");
    const savedQuery = $derived(music.savedQueue({ guild, track: key }));
    const songsQuery = $derived(music.serverSongs({ guild, track: key }));
    const songs = $derived(songsQuery.current);
    const recent = $derived(songs?.recent.filter((song) => song.identifier !== track?.identifier) ?? []);
    const popular = $derived(songs?.popular.some((song) => song.plays > 1) ? songs.popular.slice(0, POPULAR_SHOWN) : []);
</script>

<div class="flex flex-col gap-6">
    {#if savedQuery.current}
        <PickUp
            {guild}
            saved={savedQuery.current}
            queueLock={access.queueLock}
            dj={access.dj}
            ondone={() => void savedQuery.refresh()}
            onopen={() => onopen(savedPage)}
        />
    {/if}

    {#if songsQuery.error && !songs}
        <EmptyState
            tone="danger"
            compact
            title="Couldn't load this server's songs"
            text={songsQuery.error.message ?? "Square didn't answer. Try again in a moment."}
            retry={() => songsQuery.refresh()}
        />
    {:else if !songs}
        <ShelfSkeleton width="w-32" />
    {:else if recent.length}
        <Shelf id="jump-back-title" icon={MaterialSymbolsHistoryRounded} title="Jump back in" meta={recent.length}>
            <ScrollRow as="ul" class="gap-3 px-2">
                {#each recent as song (song.identifier)}
                    <SongCard
                        {song}
                        subtitle={relative(song.lastPlayedAt, Math.max(now.current, song.lastPlayedAt))}
                        {sender}
                        {playLock}
                        queueLock={access.queueLock}
                    />
                {/each}
            </ScrollRow>
        </Shelf>
    {/if}

    {#if track && !track.isStream}
        <LikeThis {guild} {track} {sender} {playLock} queueLock={access.queueLock} {onopen} />
    {/if}

    {#if popular.length}
        <Shelf id="popular-title" icon={MaterialSymbolsLocalFireDepartmentRounded} title="Popular in this server" meta={popular.length}>
            <SongList
                songs={popular}
                {sender}
                cutLock={playLock}
                queueLock={access.queueLock}
                numbered
                columns
                detail={(song) => plural(song.plays, "play")}
            />
        </Shelf>
    {/if}

    <ChartsShelf {guild} {sender} {playLock} queueLock={access.queueLock} {onopen} />
    <ExploreShelves {guild} {sender} {playLock} queueLock={access.queueLock} {onopen} />
</div>
