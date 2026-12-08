<script lang="ts">
    import Cover from "#lib/components/ui/Cover.svelte";
    import type { Snippet } from "svelte";
    import CoverPlay from "./CoverPlay.svelte";

    let {
        title,
        subtitle,
        artworkUrl,
        round = false,
        onopen,
        play,
    }: {
        title: string;
        subtitle: string | Snippet;
        artworkUrl: string | null;
        round?: boolean;
        onopen: () => void;
        play?: { onplay: () => void; lock: string | null; busy: boolean };
    } = $props();

    const radius = $derived(round ? "rounded-icon" : "rounded-2xl");
</script>

<!-- The title's button stretches over the whole card, and the cover's play button sits above it -->
<li class={["group relative flex w-36 shrink-0 flex-col gap-2", round && "items-center text-center"]}>
    {#if play}
        <CoverPlay
            src={artworkUrl}
            size="size-36"
            {radius}
            big
            label={title}
            {...play}
            class="pointer-events-none z-10 [&_button]:pointer-events-auto"
        />
    {:else}
        <span class="flex shrink-0 transition-transform duration-300 ease-out group-hover:scale-108 motion-reduce:transition-none">
            <Cover src={artworkUrl} lazy class={["size-36", radius]} />
        </span>
    {/if}
    <span class="flex w-full min-w-0 flex-col">
        <button
            type="button"
            class="line-clamp-2 text-sm leading-snug font-semibold outline-none after:absolute after:-inset-1 after:rounded-2xl focus-visible:after:ring-2 focus-visible:after:ring-accent/60"
            class:text-left={!round}
            onclick={onopen}
        >
            {title}
        </button>
        <span class="truncate text-xs text-gray-400">
            {#if typeof subtitle === "string"}{subtitle}{:else}{@render subtitle()}{/if}
        </span>
    </span>
</li>
