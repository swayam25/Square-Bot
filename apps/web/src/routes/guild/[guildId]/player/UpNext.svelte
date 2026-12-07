<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Avatar from "#lib/components/ui/Avatar.svelte";
    import Cover from "#lib/components/ui/Cover.svelte";
    import { time } from "#lib/format.ts";
    import type { QueueState } from "@square/api-client";
    import type { ClassValue } from "svelte/elements";
    import MaterialSymbolsChevronRightRounded from "~icons/material-symbols/chevron-right-rounded";

    let { queue, onclick, class: className }: { queue: QueueState | undefined; onclick: () => void; class?: ClassValue } = $props();

    const next = $derived(queue?.tracks[0] ?? queue?.autoplay[0] ?? null);
    const picked = $derived(!queue?.tracks.length && !!queue?.autoplay.length);
</script>

<button
    type="button"
    aria-haspopup="dialog"
    class={[
        "ripple flex h-14 shrink-0 items-center gap-3 rounded-control-lg bg-white/5 pr-4 text-left transition-colors hover:bg-white/10",
        next ? "pl-2" : "pl-4",
        className,
    ]}
    {@attach ripple}
    {onclick}
>
    {#if next}<Cover src={next.artworkUrl} class="size-10 rounded-xl" />{/if}
    <span class="flex min-w-0 flex-1 flex-col">
        <span class="font-mono text-2xs font-semibold tracking-wider text-gray-400 uppercase">
            {picked ? "Up next · autoplay" : "Up next"}
        </span>
        {#if next}
            <span class="truncate text-sm font-medium">{next.title} <span class="font-normal text-gray-400">· {next.author}</span></span>
        {:else}
            <span class="text-sm text-gray-400">{queue ? "Nothing queued" : "Loading the queue"}</span>
        {/if}
    </span>
    {#if next?.requester && !picked}
        <Avatar src={next.requester.avatarUrl} name={next.requester.name} class="size-5 shrink-0 text-2xs" />
    {/if}
    {#if next}
        <span class="shrink-0 font-mono text-xs text-gray-400">{next.isStream ? "Live" : time(next.lengthMs)}</span>
    {:else}
        <MaterialSymbolsChevronRightRounded class="size-5 shrink-0 text-gray-400" />
    {/if}
</button>
