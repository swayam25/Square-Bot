<script lang="ts">
    import Button from "#lib/components/ui/Button.svelte";
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import ScrollRow from "#lib/components/ui/ScrollRow.svelte";
    import Select from "#lib/components/ui/Select.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { GLOBAL_REGION, regionFlag, regionName } from "#lib/music/catalog.ts";
    import * as music from "#lib/music/music.remote.ts";
    import { load, save } from "#lib/storage.ts";
    import type { CatalogCharts } from "@square/api-client";
    import MaterialSymbolsArrowDropDownRounded from "~icons/material-symbols/arrow-drop-down-rounded";
    import MaterialSymbolsArrowDropUpRounded from "~icons/material-symbols/arrow-drop-up-rounded";
    import MaterialSymbolsLeaderboardRounded from "~icons/material-symbols/leaderboard-rounded";
    import MaterialSymbolsMicExternalOnRounded from "~icons/material-symbols/mic-external-on-rounded";
    import MaterialSymbolsPlayArrowRounded from "~icons/material-symbols/play-arrow-rounded";
    import MaterialSymbolsQueueMusicRounded from "~icons/material-symbols/queue-music-rounded";
    import MaterialSymbolsTrendingUpRounded from "~icons/material-symbols/trending-up-rounded";
    import { artistPage, playlistLine, playlistPage, type BrowsePage, type Sender } from "./browse.svelte.ts";
    import CatalogCard from "./CatalogCard.svelte";
    import Shelf from "./Shelf.svelte";
    import ShelfSkeleton from "./ShelfSkeleton.svelte";
    import SongCard from "./SongCard.svelte";
    import SongList from "./SongList.svelte";
    import TrackSkeleton from "./TrackSkeleton.svelte";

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

    const STORED = "square:charts-region";
    let region = $state(load(STORED) ?? GLOBAL_REGION);

    const chartsQuery = $derived(music.catalogCharts({ guild, region }));
    // The last region's charts stay up while the next one loads, so the picker never drops out from under the member
    let last = $state<CatalogCharts | null>(null);
    $effect(() => {
        if (chartsQuery.current) last = chartsQuery.current;
    });
    const charts = $derived(chartsQuery.current ?? last);

    const options = $derived(
        (charts?.regions ?? [])
            .map((code) => ({ value: code, label: regionName(code), emoji: regionFlag(code) }))
            .sort((a, b) => (a.value === GLOBAL_REGION ? -1 : b.value === GLOBAL_REGION ? 1 : a.label.localeCompare(b.label))),
    );

    // The region asked for until its charts land, then the one YouTube Music answered with
    const shown = $derived(chartsQuery.current?.region ?? region);

    function pick(next: string | null) {
        if (!next || next === shown) return;
        region = next;
        save(STORED, next);
    }
</script>

{#snippet trend(to: CatalogCharts["artists"][number]["trend"])}
    {#if to === "up"}
        <MaterialSymbolsArrowDropUpRounded aria-label="rising" class="-mx-0.5 inline size-4 align-middle text-emerald-400" />
    {:else if to === "down"}
        <MaterialSymbolsArrowDropDownRounded aria-label="falling" class="-mx-0.5 inline size-4 align-middle text-red-400" />
    {/if}
{/snippet}

{#snippet picker()}
    <Select title="Charts region" {options} bind:value={() => shown, pick} disabled={!charts} class="w-48" />
{/snippet}

{#if chartsQuery.error && !charts}
    <EmptyState
        tone="danger"
        compact
        title="Couldn't load the charts"
        text={chartsQuery.error.message ?? "Square didn't answer. Try again in a moment."}
        retry={() => chartsQuery.refresh()}
    />
{:else if !charts}
    <div aria-label="Loading the charts" aria-busy="true" class="flex flex-col gap-6">
        <TrackSkeleton label="Loading the top songs" count={10} end={["time", "add"]} numbered columns />
        <ShelfSkeleton width="w-24" />
        <ShelfSkeleton />
        <ShelfSkeleton width="w-28" round />
    </div>
{:else}
    <div class={["flex flex-col gap-6 transition-opacity", !chartsQuery.current && "opacity-60"]} aria-busy={!chartsQuery.current}>
        <Shelf id="charts-title" icon={MaterialSymbolsLeaderboardRounded} title="Top songs" action={picker}>
            {#if charts.topSongs.length}
                <SongList songs={charts.topSongs} {sender} cutLock={playLock} {queueLock} numbered columns />
                {#if charts.top}
                    {@const top = charts.top}
                    <Button variant="ghost" size="sm" class="w-fit" onclick={() => onopen(playlistPage(top))}>See the whole chart</Button>
                {/if}
            {:else}
                <p class="px-2 text-sm text-gray-400">No top songs for {regionName(charts.region)} right now.</p>
            {/if}
        </Shelf>

        {#if charts.trending && charts.trendingSongs.length}
            {@const trending = charts.trending}
            {#snippet playAll()}
                <Tooltip content={playLock}>
                    <Button
                        variant="ghost"
                        size="xs"
                        loading={sender.busy(`playlist:${trending.id}`, true)}
                        disabled={!!playLock}
                        onclick={() => sender.send(`playlist:${trending.id}`, trending.playUrl, true)}
                    >
                        {#if !sender.busy(`playlist:${trending.id}`, true)}<MaterialSymbolsPlayArrowRounded />{/if}Play all
                    </Button>
                </Tooltip>
            {/snippet}
            <Shelf
                id="chart-trending-title"
                icon={MaterialSymbolsTrendingUpRounded}
                title="Trending"
                meta={charts.trendingSongs.length}
                action={playAll}
            >
                <ScrollRow as="ul" class="gap-3 px-2">
                    {#each charts.trendingSongs as song (song.identifier)}
                        <SongCard {song} subtitle={song.author} {sender} {playLock} {queueLock} />
                    {/each}
                </ScrollRow>
            </Shelf>
        {/if}

        {#if charts.playlists.length}
            <Shelf id="chart-lists-title" icon={MaterialSymbolsQueueMusicRounded} title="Chart playlists" meta={charts.playlists.length}>
                <ScrollRow as="ul" class="gap-3 px-2">
                    {#each charts.playlists as list (list.id)}
                        <CatalogCard
                            title={list.title}
                            subtitle={playlistLine(list)}
                            artworkUrl={list.artworkUrl}
                            onopen={() => onopen(playlistPage(list))}
                            play={{
                                onplay: () => sender.send(`playlist:${list.id}`, list.playUrl, true),
                                lock: playLock,
                                busy: sender.busy(`playlist:${list.id}`, true),
                            }}
                        />
                    {/each}
                </ScrollRow>
            </Shelf>
        {/if}

        {#if charts.artists.length}
            <Shelf id="chart-artists-title" icon={MaterialSymbolsMicExternalOnRounded} title="Top artists" meta={charts.artists.length}>
                <ScrollRow as="ul" class="gap-3 px-2">
                    {#each charts.artists as artist (artist.id)}
                        {#snippet line()}
                            {#if artist.rank}#{artist.rank}{@render trend(
                                    artist.trend,
                                )}{/if}{#if artist.rank && artist.subscribers}&nbsp;·&nbsp;{/if}{#if artist.subscribers}{artist.subscribers} subscribers{:else if !artist.rank}Artist{/if}
                        {/snippet}
                        <CatalogCard
                            title={artist.name}
                            subtitle={line}
                            artworkUrl={artist.artworkUrl}
                            round
                            onopen={() => onopen(artistPage(artist))}
                        />
                    {/each}
                </ScrollRow>
            </Shelf>
        {/if}
    </div>
{/if}
