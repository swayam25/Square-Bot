<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import type { Track } from "@square/api-client";
    import MaterialSymbolsAddRounded from "~icons/material-symbols/add-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";
    import type { Sender } from "./browse.svelte.ts";
    import CoverPlay from "./CoverPlay.svelte";

    let {
        song,
        subtitle,
        sender,
        playLock,
        queueLock,
        onadded,
    }: {
        song: Track;
        subtitle?: string;
        sender: Sender;
        playLock: string | null;
        queueLock: string | null;
        onadded?: () => void;
    } = $props();

    const adding = $derived(sender.busy(song.identifier, false));

    async function add() {
        if (await sender.send(song.identifier, song.uri, false)) onadded?.();
    }
</script>

<li class="group flex w-36 shrink-0 flex-col gap-2">
    <CoverPlay
        src={song.artworkUrl}
        size="size-36"
        radius="rounded-2xl"
        big
        label={song.title}
        lock={playLock}
        busy={sender.busy(song.identifier, true)}
        onplay={() => sender.send(song.identifier, song.uri, true)}
    />
    <span class="flex items-start gap-1">
        <span class="flex min-w-0 flex-1 flex-col">
            <span class="line-clamp-2 text-sm leading-snug font-semibold">{song.title}</span>
            {#if subtitle}<span class="truncate text-xs text-gray-400">{subtitle}</span>{/if}
        </span>
        <Tooltip content={queueLock ?? "Add to the queue"}>
            <button
                type="button"
                aria-label="Add {song.title} to the queue"
                aria-busy={adding}
                disabled={!!queueLock || adding || !song.uri}
                class="ripple flex size-8 shrink-0 items-center justify-center rounded-xl bg-white/10 text-gray-100 transition-colors hover:bg-white/20 disabled:opacity-40"
                {@attach ripple}
                onclick={add}
            >
                {#if adding}<SvgSpinners90RingWithBg class="size-4" />{:else}<MaterialSymbolsAddRounded class="size-5" />{/if}
            </button>
        </Tooltip>
    </span>
</li>
