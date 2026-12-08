<script lang="ts" generics="Song extends Track & { explicit?: boolean }">
    import { ripple } from "#lib/attachments/ripple.ts";
    import { visible } from "#lib/attachments/visible.ts";
    import Chip from "#lib/components/ui/Chip.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { time } from "#lib/format.ts";
    import type { Track } from "@square/api-client";
    import MaterialSymbolsAddRounded from "~icons/material-symbols/add-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";
    import type { Sender } from "./browse.svelte.ts";
    import TrackRow from "./TrackRow.svelte";

    let {
        songs,
        sender,
        cutLock,
        queueLock,
        numbered = false,
        columns = false,
        detail,
        onadded,
        loadAt = -1,
        onnear,
    }: {
        songs: Song[];
        sender: Sender;
        cutLock: string | null;
        queueLock: string | null;
        numbered?: boolean;
        columns?: boolean;
        // Shown in place of the length, like a play count
        detail?: (song: Song) => string;
        onadded?: () => void;
        loadAt?: number;
        onnear?: () => void;
    } = $props();

    async function add(song: Track) {
        if (await sender.send(song.identifier, song.uri, false)) onadded?.();
    }
</script>

<ol class={["grid gap-1", columns && "@2xl:grid-cols-2 @2xl:gap-x-4"]}>
    {#each songs as song, i (`${i}:${song.identifier}`)}
        {@const adding = sender.busy(song.identifier, false)}
        <li
            {@attach i === loadAt && onnear && visible(onnear)}
            class="group flex min-w-0 items-center gap-2 rounded-2xl p-2 transition-colors [contain-intrinsic-size:auto_4rem] [content-visibility:auto] hover:bg-gray-800"
        >
            {#if numbered}<span class="w-6 shrink-0 text-center font-mono text-xs text-gray-400">{i + 1}</span>{/if}
            <TrackRow
                track={song}
                play={{ onplay: () => sender.send(song.identifier, song.uri, true), lock: cutLock, busy: sender.busy(song.identifier, true) }}
            >
                {#snippet trailing()}
                    <span class="flex shrink-0 items-center gap-2">
                        {#if song.explicit}
                            <Tooltip content="Explicit"><Chip tone="muted" size="sm">E</Chip></Tooltip>
                        {/if}
                        <span class="font-mono text-xs text-gray-400 pointer-coarse:hidden">
                            {detail ? detail(song) : song.isStream ? "Live" : song.lengthMs ? time(song.lengthMs) : ""}
                        </span>
                        <Tooltip content={queueLock ?? "Add to the queue"}>
                            <button
                                type="button"
                                aria-label="Add {song.title} to the queue"
                                aria-busy={adding}
                                disabled={!!queueLock || adding || !song.uri}
                                class="ripple flex size-8 shrink-0 items-center justify-center rounded-xl bg-white/10 text-gray-100 transition-colors hover:bg-white/20 disabled:opacity-40"
                                {@attach ripple}
                                onclick={() => add(song)}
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
