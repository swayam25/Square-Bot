<script lang="ts">
    import Button from "#lib/components/ui/Button.svelte";
    import Cover from "#lib/components/ui/Cover.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import type { Attachment } from "svelte/attachments";
    import MaterialSymbolsAddRounded from "~icons/material-symbols/add-rounded";
    import MaterialSymbolsPlayArrowRounded from "~icons/material-symbols/play-arrow-rounded";
    import type { Sender } from "./browse.svelte.ts";

    let {
        key,
        eyebrow,
        title,
        artworkUrl,
        round = false,
        banner = null,
        byline = [],
        meta,
        description = null,
        playUrl = null,
        sender,
        cutLock,
        queueLock,
    }: {
        key: string;
        eyebrow: string;
        title: string;
        artworkUrl: string | null;
        round?: boolean;
        banner?: string | null;
        byline?: { name: string; open?: () => void }[];
        // Null while the page loads: what the card showed stays up, the rest waits as skeletons
        meta: string[] | null;
        description?: string | null;
        playUrl?: string | null;
        sender: Sender;
        cutLock: string | null;
        queueLock: string | null;
    } = $props();

    let more = $state(false);
    let clamped = $state(false);
    const measure: Attachment<HTMLElement> = (node) => {
        const observer = new ResizeObserver(() => {
            if (!more) clamped = node.scrollHeight > node.clientHeight + 1;
        });
        observer.observe(node);
        return () => observer.disconnect();
    };
    const backdrop = $derived(banner ?? artworkUrl);
</script>

<header
    class={[
        "relative isolate flex flex-col gap-4 overflow-clip rounded-3xl bg-white/5 p-4 @md:flex-row @md:p-5",
        banner ? "min-h-64 justify-end @md:items-end" : "@md:items-center",
    ]}
>
    {#if backdrop}
        <img
            src={backdrop}
            alt=""
            aria-hidden="true"
            referrerpolicy="no-referrer"
            class={[
                "pointer-events-none absolute inset-0 -z-10 size-full object-cover",
                banner ? "mask-b-from-20% opacity-60" : "scale-150 opacity-30 blur-2xl",
            ]}
        />
    {/if}
    {#if !banner}
        <Cover src={artworkUrl} class={["size-32 @md:size-40", round ? "rounded-icon" : "rounded-2xl"]} />
    {/if}
    <div class="flex min-w-0 flex-1 flex-col gap-1">
        <span class="text-xs font-semibold text-accent">{eyebrow}</span>
        <h3 id="browse-page-title" class="line-clamp-2 font-display text-2xl font-semibold wrap-anywhere @md:text-3xl">{title}</h3>
        {#if byline.length}
            <p class="text-sm font-semibold">
                {#each byline as person, i (i)}
                    {#if i}<span class="text-gray-400">, </span>{/if}
                    {#if person.open}
                        <button
                            type="button"
                            class="rounded-md hover:underline focus-visible:outline-2 focus-visible:outline-accent"
                            onclick={person.open}
                        >
                            {person.name}
                        </button>
                    {:else}{person.name}{/if}
                {/each}
            </p>
        {/if}
        {#if meta}
            {#if meta.length}<p class="text-sm text-gray-400">{meta.join(" · ")}</p>{/if}
        {:else}
            <span aria-hidden="true" class="my-1 h-3 w-40 skeleton rounded-md"></span>
        {/if}
        {#if description}
            <p class={["max-w-prose text-sm whitespace-pre-line text-gray-300", !more && "line-clamp-2"]} {@attach measure}>{description}</p>
            {#if clamped || more}<Button variant="ghost" size="xs" class="-ml-2 w-fit" aria-expanded={more} onclick={() => (more = !more)}>
                    {more ? "Show less" : "Show more"}
                </Button>{/if}
        {/if}
        {#if !meta}
            <span aria-hidden="true" class="mt-2 flex gap-2">
                <span class="h-12 w-24 skeleton rounded-control-lg md:h-10 md:rounded-2xl"></span>
                <span class="h-12 w-28 skeleton rounded-control-lg md:h-10 md:rounded-2xl"></span>
            </span>
        {:else if playUrl}
            <span class="mt-2 flex gap-2">
                <Tooltip content={cutLock}>
                    <Button variant="primary" loading={sender.busy(key, true)} disabled={!!cutLock} onclick={() => sender.send(key, playUrl, true)}>
                        {#if !sender.busy(key, true)}<MaterialSymbolsPlayArrowRounded />{/if}Play
                    </Button>
                </Tooltip>
                <Tooltip content={queueLock}>
                    <Button loading={sender.busy(key, false)} disabled={!!queueLock} onclick={() => sender.send(key, playUrl, false)}>
                        {#if !sender.busy(key, false)}<MaterialSymbolsAddRounded />{/if}Add all
                    </Button>
                </Tooltip>
            </span>
        {/if}
    </div>
</header>
