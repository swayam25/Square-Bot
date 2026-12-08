<script lang="ts">
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import * as music from "#lib/music/music.remote.ts";
    import MaterialSymbolsHistoryRounded from "~icons/material-symbols/history-rounded";
    import type { Sender } from "./browse.svelte.ts";
    import LoadMore from "./LoadMore.svelte";
    import { Pager } from "./pager.svelte.ts";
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

    const pager = new Pager({
        key: () => saved?.savedAt,
        initial: 1,
        ready: () => !!saved,
        load: (i) => music.savedQueueTracks({ guild, offset: i * PAGE, limit: PAGE, savedAt: saved!.savedAt }),
        items: (next) => next.tracks,
        total: (next) => next.total,
        guess: () => saved?.total ?? 0,
    });
    // The bot answers null once the songs are resumed, cleared or expired
    const gone = $derived(saved === null || pager.answers.some((answer) => answer === null));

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
        {#if pager.rows.length}
            <SongList songs={pager.rows} {sender} {cutLock} {queueLock} numbered loadAt={pager.loadAt} onnear={pager.loadMore} />
        {/if}
        <LoadMore
            {pager}
            failure={pager.rows.length ? "Couldn't load more songs." : "Couldn't load the songs."}
            skeleton={{ count: pager.rows.length ? 2 : 8, end: ["time", "add"], numbered: true }}
        />
    </div>
{/if}
