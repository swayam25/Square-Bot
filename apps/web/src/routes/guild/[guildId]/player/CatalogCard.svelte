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
        small = false,
        option,
    }: {
        title: string;
        subtitle: string | Snippet;
        artworkUrl: string | null;
        round?: boolean;
        onopen: () => void;
        play?: { onplay: () => void; lock: string | null; busy: boolean };
        small?: boolean;
        // A search combobox result: the input keeps focus, so the button stays out of the tab order
        option?: { id: string; selected: boolean; onhover: () => void };
    } = $props();

    const radius = $derived(round ? "rounded-icon" : "rounded-2xl");
    const size = $derived(small ? "size-24" : "size-36");
</script>

<!-- The title's button stretches over the whole card, and the cover's play button sits above it -->
<li
    id={option?.id}
    role={option ? "option" : undefined}
    aria-selected={option?.selected}
    class={["group relative flex shrink-0 flex-col gap-2", small ? "w-24" : "w-36", round && "items-center text-center"]}
    onmouseenter={option?.onhover}
>
    {#if play}
        <CoverPlay src={artworkUrl} {size} {radius} big label={title} {...play} class="pointer-events-none z-10 [&_button]:pointer-events-auto" />
    {:else}
        <span
            class="flex shrink-0 transition-transform duration-300 ease-out group-hover:scale-108 group-aria-selected:scale-108 motion-reduce:transition-none"
        >
            <Cover src={artworkUrl} lazy class={[size, radius]} />
        </span>
    {/if}
    <span class="flex w-full min-w-0 flex-col">
        <button
            type="button"
            tabindex={option ? -1 : undefined}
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
