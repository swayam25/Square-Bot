<script lang="ts">
    import Avatar from "#lib/components/ui/Avatar.svelte";
    import Cover from "#lib/components/ui/Cover.svelte";
    import type { Track } from "@square/api-client";
    import type { Snippet } from "svelte";
    import CoverPlay from "./CoverPlay.svelte";

    // Spans only, so a row can sit inside a button, unless `play` adds the cover's play button
    let { track, trailing, play }: { track: Track; trailing?: Snippet; play?: { onplay: () => void; lock: string | null; busy: boolean } } = $props();
</script>

{#if play}
    <CoverPlay src={track.artworkUrl} size="size-12" radius="rounded-xl" label={track.title} {...play} />
{:else}
    <Cover src={track.artworkUrl} lazy class="size-12 rounded-xl" />
{/if}
<span class="flex min-w-0 flex-1 flex-col">
    <span class="truncate text-sm font-semibold">{track.title}</span>
    <span class="flex min-w-0 items-center gap-2 text-xs text-gray-400">
        <span class="truncate">{track.author}</span>
        {#if track.requester}
            <span aria-hidden="true">·</span>
            <span class="flex max-w-[50%] min-w-0 shrink-0 items-center gap-1">
                <Avatar src={track.requester.avatarUrl} name={track.requester.name} class="size-4 text-[0.5rem]" />
                <span class="sr-only">Added by</span>
                <span class="truncate">{track.requester.name}</span>
            </span>
        {/if}
    </span>
</span>
{#if trailing}{@render trailing()}{/if}
