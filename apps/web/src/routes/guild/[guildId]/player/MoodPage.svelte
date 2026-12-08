<script lang="ts">
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import { plural } from "#lib/format.ts";
    import * as music from "#lib/music/music.remote.ts";
    import { playlistLine, playlistPage, type BrowsePage, type Sender } from "./browse.svelte.ts";
    import CatalogCard from "./CatalogCard.svelte";

    let {
        guild,
        page,
        sender,
        cutLock,
        onopen,
    }: {
        guild: string;
        page: BrowsePage & { kind: "mood" };
        sender: Sender;
        cutLock: string | null;
        onopen: (page: BrowsePage) => void;
    } = $props();

    const featuredQuery = $derived(music.catalogFeatured({ guild, mood: page.id }));
    const lists = $derived(featuredQuery.current);
</script>

<section aria-labelledby="browse-page-title" class="flex flex-col gap-4">
    <div class="flex flex-col gap-0.5 px-2">
        <span class="text-xs font-semibold text-accent">Playlists for</span>
        <h2 id="browse-page-title" class="font-display text-2xl font-semibold">{page.title}</h2>
        {#if lists}
            <span class="text-sm text-gray-400">{plural(lists.length, "playlist")}</span>
        {:else}
            <span class="h-5 w-48 skeleton rounded-md"></span>
        {/if}
    </div>
    {#if featuredQuery.error && !lists}
        <EmptyState
            tone="danger"
            compact
            title="Couldn't load these playlists"
            text={featuredQuery.error.message ?? "Square didn't answer. Try again in a moment."}
            retry={() => featuredQuery.refresh()}
        />
    {:else if !lists}
        <div aria-label="Loading the playlists" aria-busy="true" class="grid grid-cols-[repeat(auto-fill,9rem)] justify-between gap-x-3 gap-y-5 px-2">
            {#each { length: 12 }, i (i)}
                <span class="flex flex-col gap-2">
                    <span class="size-36 skeleton rounded-2xl"></span>
                    <span class="h-4 w-4/5 skeleton rounded-md"></span>
                    <span class="h-3 w-10 skeleton rounded-md"></span>
                </span>
            {/each}
        </div>
    {:else if !lists.length}
        <p class="px-2 text-sm text-gray-400">No playlists for this right now.</p>
    {:else}
        <ul class="grid grid-cols-[repeat(auto-fill,9rem)] justify-between gap-x-3 gap-y-5 px-2">
            {#each lists as list (list.id)}
                <CatalogCard
                    title={list.title}
                    subtitle={playlistLine(list)}
                    artworkUrl={list.artworkUrl}
                    onopen={() => onopen(playlistPage(list))}
                    play={{
                        onplay: () => sender.send(`playlist:${list.id}`, list.playUrl, true),
                        lock: cutLock,
                        busy: sender.busy(`playlist:${list.id}`, true),
                    }}
                />
            {/each}
        </ul>
    {/if}
</section>
