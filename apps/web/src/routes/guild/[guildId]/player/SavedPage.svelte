<script lang="ts">
    import { visible } from "#lib/attachments/visible.ts";
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import * as music from "#lib/music/music.remote.ts";
    import MaterialSymbolsHistoryRounded from "~icons/material-symbols/history-rounded";
    import type { Sender } from "./browse.svelte.ts";
    import PickUp from "./PickUp.svelte";
    import SongList from "./SongList.svelte";
    import TrackSkeleton from "./TrackSkeleton.svelte";

    let {
        guild,
        track,
        sender,
        cutLock,
        queueLock,
        dj,
        onback,
    }: {
        guild: string;
        // The same key the home's card reads with, so both share one copy
        track: string;
        sender: Sender;
        cutLock: string | null;
        queueLock: string | null;
        dj: boolean;
        onback: () => void;
    } = $props();

    // The bot's SAVED_PAGE
    const PAGE = 50;

    const savedQuery = $derived(music.savedQueue({ guild, track }));
    const saved = $derived(savedQuery.current);

    let pageCount = $state(1);
    const pages = $derived(
        saved
            ? Array.from({ length: pageCount }, (_, i) => music.savedQueueTracks({ guild, offset: i * PAGE, limit: PAGE, savedAt: saved.savedAt }))
            : [],
    );
    // Stops at the first page still loading, so rows never land out of order
    const landed = $derived.by(() => {
        const waiting = pages.findIndex((page) => page.current === undefined);
        return waiting === -1 ? pages.length : waiting;
    });
    const songs = $derived(pages.slice(0, landed).flatMap((page) => page.current?.tracks ?? []));
    const gone = $derived(saved === null || pages.slice(0, landed).some((page) => page.current === null));
    const failed = $derived(pages.find((page) => page.current === undefined && page.error));
    const fetching = $derived(!failed && landed < pages.length);
    const total = $derived(pages[landed - 1]?.current?.total ?? saved?.total ?? 0);
    const more = $derived(!gone && !fetching && !failed && songs.length < total);

    function loadMore() {
        if (more) pageCount += 1;
    }

    function done() {
        void savedQuery.refresh();
        onback();
    }
</script>

{#if savedQuery.error && saved === undefined}
    <EmptyState
        tone="danger"
        compact
        title="Couldn't load the saved songs"
        text={savedQuery.error.message ?? "Square didn't answer. Try again in a moment."}
        retry={() => savedQuery.refresh()}
    />
{:else if saved === undefined}
    <div aria-label="Loading the saved songs" aria-busy="true" class="flex flex-col gap-4">
        <div class="flex items-center gap-4 rounded-3xl bg-white/5 p-4">
            <span class="size-24 shrink-0 skeleton rounded-2xl"></span>
            <span class="flex min-w-0 flex-1 flex-col gap-2">
                <span class="h-3 w-32 skeleton rounded-md"></span>
                <span class="h-6 w-3/5 skeleton rounded-md"></span>
                <span class="h-3 w-2/5 skeleton rounded-md"></span>
            </span>
        </div>
        <TrackSkeleton label="Loading the saved songs" end={["time", "add"]} numbered />
    </div>
{:else if gone || !saved}
    <EmptyState
        icon={MaterialSymbolsHistoryRounded}
        title="These songs are gone"
        text="Someone resumed or cleared them, or a week went by since they were saved."
    />
{:else}
    <div class="flex flex-col gap-4">
        <PickUp {guild} {saved} {queueLock} {dj} ondone={done} />
        {#if songs.length}
            <SongList {songs} {sender} {cutLock} {queueLock} numbered />
        {/if}
        {#if more}
            <!-- Remounts once a page lands, so a jump straight to the end keeps loading -->
            <div aria-hidden="true" class="h-px" {@attach visible(loadMore)}></div>
        {/if}
        {#if failed}
            <EmptyState
                tone="danger"
                compact
                title="Couldn't load more songs"
                text={failed.error?.message ?? "Square didn't answer. Try again in a moment."}
                retry={() => failed.refresh()}
            />
        {:else if fetching}
            <TrackSkeleton label="Loading more songs" count={songs.length ? 4 : 8} end={["time", "add"]} numbered />
        {/if}
    </div>
{/if}
