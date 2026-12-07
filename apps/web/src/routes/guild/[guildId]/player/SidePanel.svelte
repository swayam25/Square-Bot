<script lang="ts">
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import OverlayScrollbar from "#lib/components/ui/OverlayScrollbar.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { formatCount } from "#lib/format.ts";
    import { Tabs } from "@ark-ui/svelte/tabs";
    import type { PlayerState, QueueState } from "@square/api-client";
    import type { Component } from "svelte";
    import { cubicOut } from "svelte/easing";
    import { fly } from "svelte/transition";
    import MaterialSymbolsHistoryRounded from "~icons/material-symbols/history-rounded";
    import MaterialSymbolsLyricsRounded from "~icons/material-symbols/lyrics-rounded";
    import MaterialSymbolsQueueMusicRounded from "~icons/material-symbols/queue-music-rounded";
    import History from "./History.svelte";
    import Lyrics from "./Lyrics.svelte";
    import { cutInLock, locked, type Access, type Tab } from "./player.ts";
    import Queue from "./Queue.svelte";
    import TrackSkeleton from "./TrackSkeleton.svelte";
    import UpNext from "./UpNext.svelte";

    let {
        guild,
        player,
        queue,
        position,
        online,
        lyricsOff,
        access,
        tab = $bindable(),
        sheet = false,
    }: {
        guild: string;
        player: PlayerState;
        queue: QueueState | undefined;
        position: number;
        online: boolean;
        lyricsOff: string | false;
        access: Access;
        tab: Tab;
        sheet?: boolean;
    } = $props();

    let queueList = $state<HTMLElement | null>(null);
    let historyList = $state<HTMLElement | null>(null);
    const track = $derived(player.track);
    const contain = $derived(sheet ? "overscroll-contain" : "lg:overscroll-contain");
    const ORDER: Tab[] = ["lyrics", "queue", "history"];
    let direction = $state(1);
    function choose(next: Tab) {
        direction = ORDER.indexOf(next) >= ORDER.indexOf(tab) ? 1 : -1;
        tab = next;
    }

    const tabs = $derived<{ value: Tab; label: string; icon: Component; count?: number; disabled: string | false }[]>([
        { value: "lyrics", label: "Lyrics", icon: MaterialSymbolsLyricsRounded, disabled: tab === "lyrics" ? false : lyricsOff },
        { value: "queue", label: "Up next", icon: MaterialSymbolsQueueMusicRounded, count: queue?.total, disabled: false },
        { value: "history", label: "History", icon: MaterialSymbolsHistoryRounded, disabled: false },
    ]);
</script>

{#snippet body(value: Tab)}
    <div class="flex min-h-0 flex-1 flex-col" in:fly={{ x: 24 * direction, duration: sheet ? 0 : 300, easing: cubicOut }}>
        {#if value === "queue"}
            <div class="relative min-h-0 flex-1">
                <div bind:this={queueList} class={["size-full overflow-y-auto px-2 pt-1 pb-6 md:px-4", contain]}>
                    {#if queue}<Queue
                            {guild}
                            {queue}
                            {access}
                            {track}
                            autoplay={player.autoplay}
                            cutLock={cutInLock(player, access)}
                        />{:else}<TrackSkeleton label="Loading the queue" />{/if}
                </div>
                <OverlayScrollbar viewport={queueList} inset={16} />
            </div>
        {:else if value === "history"}
            <div class="relative min-h-0 flex-1">
                <div bind:this={historyList} class={["size-full overflow-y-auto px-2 pt-1 pb-6 md:px-4", contain]}>
                    <History {guild} {access} cutLock={cutInLock(player, access)} />
                </div>
                <OverlayScrollbar viewport={historyList} inset={16} />
            </div>
        {:else}
            <!-- Fills the panel whatever state the lyrics are in, so the up next row below never moves -->
            <div class="flex min-h-0 flex-1 flex-col">
                {#if track && !track.isStream}
                    {#key track.identifier}
                        <Lyrics {guild} {track} {position} playing={!player.paused && online} lock={locked(access)} {contain} />
                    {/key}
                {:else}
                    <EmptyState icon={MaterialSymbolsLyricsRounded} title="No lyrics" text={lyricsOff || "Lyrics show up while a song plays"} />
                {/if}
            </div>
            {#if !sheet}<UpNext {queue} class="mx-4 mb-4" onclick={() => choose("queue")} />{/if}
        {/if}
    </div>
{/snippet}

{#if sheet}
    <section aria-label={{ queue: "Up next", history: "History", lyrics: "Lyrics" }[tab]} class="flex min-h-0 flex-1 flex-col">
        {@render body(tab)}
    </section>
{:else}
    <Tabs.Root
        value={tab}
        onValueChange={(details) => choose(details.value as Tab)}
        lazyMount
        unmountOnExit
        class="relative isolate flex h-144 shrink-0 flex-col overflow-clip rounded-card bg-gray-900 lg:h-auto lg:min-h-0 lg:shrink"
    >
        {#if track?.artworkUrl}
            <img
                src={track.artworkUrl}
                alt=""
                aria-hidden="true"
                referrerpolicy="no-referrer"
                class="pointer-events-none absolute inset-x-0 top-0 -z-10 h-96 w-full scale-125 mask-b-from-0% object-cover opacity-25 blur-3xl"
            />
        {/if}
        <Tabs.List aria-label="Panel" class="relative flex shrink-0 gap-6 px-6 pt-4">
            {#each tabs as option (option.value)}
                <Tooltip content={option.disabled || null}>
                    <Tabs.Trigger
                        value={option.value}
                        disabled={!!option.disabled}
                        class="flex h-12 items-center gap-2 text-[0.9375rem] font-semibold text-gray-400 transition-colors hover:text-gray-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-40 data-selected:text-gray-50"
                    >
                        <option.icon aria-hidden="true" class="size-5 shrink-0" />{option.label}
                        {#if option.count}<span class="font-mono text-xs font-normal text-gray-400">{formatCount(option.count)}</span>{/if}
                    </Tabs.Trigger>
                </Tooltip>
            {/each}
            <Tabs.Indicator class="bottom-0 h-0.5 w-(--width) rounded-full bg-accent" />
        </Tabs.List>
        {#each tabs as option (option.value)}
            <Tabs.Content value={option.value} class="flex min-h-0 flex-1 flex-col pt-2 outline-none data-[state=closed]:hidden">
                {@render body(option.value)}
            </Tabs.Content>
        {/each}
    </Tabs.Root>
{/if}
