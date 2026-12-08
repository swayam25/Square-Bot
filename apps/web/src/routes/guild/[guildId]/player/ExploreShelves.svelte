<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Button from "#lib/components/ui/Button.svelte";
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import ScrollRow from "#lib/components/ui/ScrollRow.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import * as music from "#lib/music/music.remote.ts";
    import { SvelteSet } from "svelte/reactivity";
    import MaterialSymbolsCategoryRounded from "~icons/material-symbols/category-rounded";
    import MaterialSymbolsNewReleases from "~icons/material-symbols/new-releases";
    import MaterialSymbolsPlayArrowRounded from "~icons/material-symbols/play-arrow-rounded";
    import MaterialSymbolsTrendingUpRounded from "~icons/material-symbols/trending-up-rounded";
    import { albumLine, albumPage, moodPage, type BrowsePage, type Sender } from "./browse.svelte.ts";
    import CatalogCard from "./CatalogCard.svelte";
    import HeadingSkeleton from "./HeadingSkeleton.svelte";
    import Shelf from "./Shelf.svelte";
    import ShelfSkeleton from "./ShelfSkeleton.svelte";
    import SongCard from "./SongCard.svelte";

    let {
        guild,
        sender,
        playLock,
        queueLock,
        onopen,
    }: {
        guild: string;
        sender: Sender;
        playLock: string | null;
        queueLock: string | null;
        onopen: (page: BrowsePage) => void;
    } = $props();

    const MOODS_SHOWN = 12;

    const exploreQuery = $derived(music.catalogExplore(guild));
    const explore = $derived(exploreQuery.current);
    const opened = new SvelteSet<string>();
</script>

{#snippet tileSkeleton()}
    <div aria-hidden="true" class="flex flex-col gap-2">
        <HeadingSkeleton width="w-36" />
        <div class="grid grid-cols-2 gap-2 px-2 @md:grid-cols-3 @2xl:grid-cols-4">
            {#each { length: MOODS_SHOWN }, i (i)}<span class="h-12 skeleton rounded-2xl"></span>{/each}
        </div>
    </div>
{/snippet}

{#if exploreQuery.error && !explore}
    <EmptyState
        tone="danger"
        compact
        title="Couldn't load what's new"
        text={exploreQuery.error.message ?? "Square didn't answer. Try again in a moment."}
        retry={() => exploreQuery.refresh()}
    />
{:else if !explore}
    <div aria-label="Loading what's new" aria-busy="true" class="flex flex-col gap-6">
        <ShelfSkeleton width="w-32" />
        <ShelfSkeleton width="w-24" />
        {@render tileSkeleton()}
    </div>
{:else}
    {#if explore.newReleases.length}
        <Shelf id="new-releases-title" icon={MaterialSymbolsNewReleases} title="New releases" meta={explore.newReleases.length}>
            <ScrollRow as="ul" class="gap-3 px-2">
                {#each explore.newReleases as album (album.id)}
                    <CatalogCard
                        title={album.title}
                        subtitle={albumLine(album)}
                        artworkUrl={album.artworkUrl}
                        onopen={() => onopen(albumPage(album))}
                        play={album.playUrl
                            ? {
                                  onplay: () => sender.send(`album:${album.id}`, album.playUrl, true),
                                  lock: playLock,
                                  busy: sender.busy(`album:${album.id}`, true),
                              }
                            : undefined}
                    />
                {/each}
            </ScrollRow>
        </Shelf>
    {/if}

    {#if explore.trending.length}
        {#snippet playAll()}
            {@const url = explore.trendingPlayUrl}
            {#if url}
                <Tooltip content={playLock}>
                    <Button
                        variant="ghost"
                        size="xs"
                        loading={sender.busy("trending", true)}
                        disabled={!!playLock}
                        onclick={() => sender.send("trending", url, true)}
                    >
                        {#if !sender.busy("trending", true)}<MaterialSymbolsPlayArrowRounded />{/if}Play all
                    </Button>
                </Tooltip>
            {/if}
        {/snippet}
        <Shelf id="trending-title" icon={MaterialSymbolsTrendingUpRounded} title="Trending" meta={explore.trending.length} action={playAll}>
            <ScrollRow as="ul" class="gap-3 px-2">
                {#each explore.trending as song (song.identifier)}
                    <SongCard {song} subtitle={song.author} {sender} {playLock} {queueLock} />
                {/each}
            </ScrollRow>
        </Shelf>
    {/if}

    {#each explore.moods as group (group.title)}
        {@const all = opened.has(group.title)}
        {@const id = `moods-${group.title.toLowerCase().replace(/\W+/g, "-")}-title`}
        {#snippet toggle()}
            {#if group.moods.length > MOODS_SHOWN}
                <Button variant="ghost" size="xs" aria-expanded={all} onclick={() => (all ? opened.delete(group.title) : opened.add(group.title))}>
                    {all ? "Show less" : "Show all"}
                </Button>
            {/if}
        {/snippet}
        <Shelf {id} icon={MaterialSymbolsCategoryRounded} title={group.title} meta={group.moods.length} action={toggle}>
            <ul class="grid grid-cols-2 gap-2 px-2 @md:grid-cols-3 @2xl:grid-cols-4">
                {#each all ? group.moods : group.moods.slice(0, MOODS_SHOWN) as mood (mood)}
                    <li class="flex">
                        <button
                            type="button"
                            class="ripple flex h-12 min-w-0 flex-1 items-center rounded-2xl bg-white/5 px-4 text-left text-sm font-semibold transition-colors hover:bg-white/10"
                            {@attach ripple}
                            onclick={() => onopen(moodPage(mood))}
                        >
                            <span class="truncate">{mood}</span>
                        </button>
                    </li>
                {/each}
            </ul>
        </Shelf>
    {/each}
{/if}
