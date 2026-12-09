<script lang="ts">
    import Button from "#lib/components/ui/Button.svelte";
    import Cover from "#lib/components/ui/Cover.svelte";
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import ScrollRow from "#lib/components/ui/ScrollRow.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { time } from "#lib/format.ts";
    import * as music from "#lib/music/music.remote.ts";
    import type { Track } from "@square/api-client";
    import MaterialSymbolsAddRounded from "~icons/material-symbols/add-rounded";
    import MaterialSymbolsArtistRounded from "~icons/material-symbols/artist-rounded";
    import MaterialSymbolsGroupsRounded from "~icons/material-symbols/groups-rounded";
    import MaterialSymbolsPlayArrowRounded from "~icons/material-symbols/play-arrow-rounded";
    import MaterialSymbolsRadioRounded from "~icons/material-symbols/radio-rounded";
    import { artistPage, type BrowsePage, type Sender } from "./browse.svelte.ts";
    import CatalogCard from "./CatalogCard.svelte";
    import HeadingSkeleton from "./HeadingSkeleton.svelte";
    import Shelf from "./Shelf.svelte";
    import ShelfSkeleton from "./ShelfSkeleton.svelte";
    import SongCard from "./SongCard.svelte";
    import SongList from "./SongList.svelte";
    import TrackSkeleton from "./TrackSkeleton.svelte";

    let {
        guild,
        track,
        sender,
        playLock,
        queueLock,
        onopen,
    }: {
        guild: string;
        track: Track;
        sender: Sender;
        playLock: string | null;
        queueLock: string | null;
        onopen: (page: BrowsePage) => void;
    } = $props();

    const suggestionsQuery = $derived(music.musicSuggestions({ guild, track: track.identifier }));
    const found = $derived(suggestionsQuery.current);
    const top = $derived(found?.similar[0]);
    const similar = $derived(found?.similar.slice(1) ?? []);
    const refresh = () => void suggestionsQuery.refresh();

    async function send(song: Track, now: boolean) {
        if ((await sender.send(song.identifier, song.uri, now)) && !now) refresh();
    }
</script>

{#if suggestionsQuery.error && !found}
    <EmptyState
        tone="danger"
        compact
        title="Couldn't load suggestions"
        text={suggestionsQuery.error.message ?? "Square didn't answer. Try again in a moment."}
        retry={() => suggestionsQuery.refresh()}
    />
{:else if !found}
    <!-- Shaped like the shelves below, so nothing jumps when they land -->
    <div aria-label="Loading suggestions" aria-busy="true" class="flex flex-col gap-6">
        <div class="flex items-center gap-4 rounded-3xl bg-white/5 p-3">
            <span class="size-24 shrink-0 skeleton rounded-xl @md:size-32"></span>
            <span class="flex min-w-0 flex-1 flex-col gap-2">
                <span class="h-3 w-16 skeleton rounded-md"></span>
                <span class="h-5 w-3/5 skeleton rounded-md"></span>
                <span class="h-3 w-2/5 skeleton rounded-md"></span>
                <span class="mt-2 flex gap-2">
                    <span class="h-12 w-24 skeleton rounded-control-lg md:h-10 md:rounded-2xl"></span>
                    <span class="h-12 w-12 skeleton rounded-control-lg md:h-10 md:rounded-2xl @md:w-20"></span>
                </span>
            </span>
        </div>
        <ShelfSkeleton width="w-40" round />
        <ShelfSkeleton />
        <div class="flex flex-col gap-1">
            <HeadingSkeleton width="w-28" />
            <TrackSkeleton label="Loading similar songs" count={6} end={["time", "add"]} columns />
        </div>
    </div>
{:else if top || found.byArtist.length || found.artists.length}
    {#if top}
        <section aria-label="Top pick" class="relative isolate flex items-center gap-4 overflow-clip rounded-3xl bg-white/5 p-3">
            {#if top.artworkUrl}
                <img
                    src={top.artworkUrl}
                    alt=""
                    aria-hidden="true"
                    referrerpolicy="no-referrer"
                    class="pointer-events-none absolute inset-0 -z-10 size-full scale-150 object-cover opacity-30 blur-2xl"
                />
            {/if}
            <Cover src={top.artworkUrl} lazy class="size-24 rounded-xl @md:size-32" />
            <div class="flex min-w-0 flex-1 flex-col gap-0.5">
                <span class="text-xs font-semibold text-accent">Top pick for what's playing</span>
                <span class="truncate font-display text-lg font-semibold @md:text-xl">{top.title}</span>
                <span class="truncate text-sm text-gray-400">
                    {top.author}{#if top.isStream || top.lengthMs}
                        · <span class="font-mono text-xs">{top.isStream ? "Live" : time(top.lengthMs)}</span>{/if}
                </span>
                <div class="mt-2 flex gap-2">
                    <Tooltip content={playLock}>
                        <Button variant="primary" loading={sender.busy(top.identifier, true)} disabled={!!playLock} onclick={() => send(top, true)}>
                            {#if !sender.busy(top.identifier, true)}<MaterialSymbolsPlayArrowRounded />{/if}Play
                        </Button>
                    </Tooltip>
                    <Tooltip content={queueLock}>
                        <Button
                            loading={sender.busy(top.identifier, false)}
                            disabled={!!queueLock}
                            aria-label="Add {top.title} to the queue"
                            onclick={() => send(top, false)}
                        >
                            {#if !sender.busy(top.identifier, false)}<MaterialSymbolsAddRounded />{/if}<span class="@max-md:sr-only">Add</span>
                        </Button>
                    </Tooltip>
                </div>
            </div>
        </section>
    {/if}

    {#if found.artists.length}
        <Shelf
            id="artists-title"
            icon={MaterialSymbolsGroupsRounded}
            title={found.artist ? `Artists like ${found.artist.name}` : "Similar artists"}
            meta={found.artists.length}
        >
            <ScrollRow as="ul" class="gap-3 px-2">
                {#each found.artists as artist (artist.id)}
                    <CatalogCard
                        title={artist.name}
                        subtitle={artist.subscribers ? `${artist.subscribers} subscribers` : "Artist"}
                        artworkUrl={artist.artworkUrl}
                        round
                        onopen={() => onopen(artistPage(artist))}
                    />
                {/each}
            </ScrollRow>
        </Shelf>
    {/if}

    {#if found.byArtist.length && found.artist}
        {@const artist = found.artist}
        {#snippet seeAll()}
            <Button variant="ghost" size="xs" onclick={() => onopen({ kind: "artist", id: artist.id, title: artist.name, artworkUrl: null })}>
                See artist
            </Button>
        {/snippet}
        <Shelf id="by-artist-title" icon={MaterialSymbolsArtistRounded} title="More by {artist.name}" meta={found.byArtist.length} action={seeAll}>
            <ScrollRow as="ul" class="gap-3 px-2">
                {#each found.byArtist as song (song.identifier)}
                    <SongCard {song} {sender} {playLock} {queueLock} onadded={refresh} />
                {/each}
            </ScrollRow>
        </Shelf>
    {/if}

    {#if similar.length}
        <Shelf id="similar-title" icon={MaterialSymbolsRadioRounded} title="Similar songs" meta={similar.length}>
            <SongList songs={similar} {sender} cutLock={playLock} {queueLock} columns onadded={refresh} />
        </Shelf>
    {/if}
{/if}
