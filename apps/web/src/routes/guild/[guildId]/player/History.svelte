<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { formatCount, time } from "#lib/format.ts";
    import * as music from "#lib/music/music.remote.ts";
    import { SvelteSet } from "svelte/reactivity";
    import MaterialSymbolsAddRounded from "~icons/material-symbols/add-rounded";
    import MaterialSymbolsHistoryRounded from "~icons/material-symbols/history-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";
    import { control, locked, type Access } from "./player.ts";
    import TrackRow from "./TrackRow.svelte";
    import TrackSkeleton from "./TrackSkeleton.svelte";

    let { guild, access, cutLock }: { guild: string; access: Access; cutLock: string | null } = $props();

    const historyQuery = $derived(music.liveHistory(guild));
    const played = $derived(historyQuery.current);
    const lock = $derived(locked(access, { own: true }));

    let busy = new SvelteSet<string>();
    async function replay(index: number, identifier: string, now = false) {
        const key = `${now ? "now" : "add"}:${index}:${identifier}`;
        busy.add(key);
        await control(music.replayTrack({ guild, index, identifier, now }), { announce: true });
        busy.delete(key);
    }
</script>

<section aria-labelledby="played" class="flex min-h-full flex-col gap-2">
    <h2 id="played" class="px-2 font-display text-lg font-semibold">
        Played {#if played}<span class="font-mono text-sm font-normal text-gray-400">{formatCount(played.length)}</span>{/if}
    </h2>
    {#if played?.length}
        <ol class="flex flex-col gap-1">
            {#each played as track, index (`${index}:${track.identifier}`)}
                {@const adding = busy.has(`add:${index}:${track.identifier}`)}
                <li class="group flex items-center gap-2 rounded-2xl p-2 transition-colors hover:bg-gray-800">
                    <TrackRow
                        {track}
                        play={{
                            onplay: () => replay(index, track.identifier, true),
                            lock: cutLock,
                            busy: busy.has(`now:${index}:${track.identifier}`),
                        }}
                    >
                        {#snippet trailing()}
                            <span class="flex shrink-0 items-center gap-2">
                                <span class="font-mono text-xs text-gray-400 pointer-coarse:hidden">
                                    {track.isStream ? "Live" : time(track.lengthMs)}
                                </span>
                                <Tooltip content={lock ?? "Add to the queue again"}>
                                    <button
                                        type="button"
                                        aria-busy={adding}
                                        disabled={!!lock || adding}
                                        class="ripple flex size-8 items-center justify-center rounded-xl bg-white/10 text-gray-100 transition-colors hover:bg-white/20 disabled:opacity-40"
                                        {@attach ripple}
                                        onclick={() => replay(index, track.identifier)}
                                    >
                                        {#if adding}<SvgSpinners90RingWithBg class="size-4" />{:else}<MaterialSymbolsAddRounded class="size-5" />{/if}
                                    </button>
                                </Tooltip>
                            </span>
                        {/snippet}
                    </TrackRow>
                </li>
            {/each}
        </ol>
    {:else if historyQuery.error}
        <EmptyState
            tone="danger"
            compact
            title="Couldn't load the history"
            text={historyQuery.error.message ?? "Square didn't answer. Try again in a moment."}
            retry={() => historyQuery.reconnect()}
        />
    {:else if played}
        <EmptyState
            icon={MaterialSymbolsHistoryRounded}
            title="Nothing played yet"
            text="Songs played in this session show up here, ready to queue again"
        />
    {:else}
        <TrackSkeleton label="Loading the history" end={["time", "add"]} />
    {/if}
</section>
