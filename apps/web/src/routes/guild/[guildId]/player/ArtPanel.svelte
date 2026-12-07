<script lang="ts">
    import Avatar from "#lib/components/ui/Avatar.svelte";
    import Cover from "#lib/components/ui/Cover.svelte";
    import { BRAND_LABELS, brandOf, LOGOS } from "#lib/music/brands.ts";
    import type { PlayerState } from "@square/api-client";

    let { player, compact = false }: { player: PlayerState; compact?: boolean } = $props();

    const track = $derived(player.track);
    const brand = $derived(track ? brandOf(track.source) : undefined);
    const source = $derived(brand ? { logo: LOGOS[brand], label: BRAND_LABELS[brand] } : undefined);
</script>

<section aria-label="Now playing" class={["flex min-h-0 w-full flex-col", compact ? "flex-1 gap-4" : "gap-6 lg:flex-1"]}>
    <div class={["@container-size grid min-h-0 w-full place-items-center", compact ? "flex-1" : "h-80 lg:h-auto lg:flex-1"]}>
        <div class="relative size-[min(100cqw,100cqh,32rem)] overflow-hidden rounded-3xl bg-black shadow-2xl shadow-black/60">
            <Cover src={track?.artworkUrl} class="size-full text-accent" />
        </div>
    </div>

    <div class={["flex w-full shrink-0 flex-col gap-1", !compact && "mx-auto max-w-lg"]}>
        {#if track}
            <div class="flex items-center gap-3">
                <h1 class={["min-w-0 flex-1 font-display font-semibold", compact ? "truncate text-2xl" : "line-clamp-2 text-3xl wrap-anywhere"]}>
                    {track.title}
                </h1>
                {#if source}
                    <span class="flex size-8 shrink-0 items-center justify-center rounded-xl bg-black/30">
                        <source.logo aria-hidden="true" class="size-5" /><span class="sr-only">From {source.label}</span>
                    </span>
                {/if}
            </div>
            <p class={["flex min-w-0 items-center gap-2 text-gray-400", compact && "text-sm"]}>
                <span class="truncate">{track.author}</span>
                {#if compact && track.requester}
                    <span aria-hidden="true">·</span>
                    <span class="flex max-w-[50%] shrink-0 items-center gap-1.5">
                        <Avatar src={track.requester.avatarUrl} name={track.requester.name} class="size-5 text-2xs" />
                        <span class="sr-only">Added by</span>
                        <span class="truncate">{track.requester.name}</span>
                    </span>
                {/if}
            </p>
            {#if !compact && track.requester}
                <p class="mt-2 flex min-w-0 items-center gap-2 text-sm text-gray-400">
                    <Avatar src={track.requester.avatarUrl} name={track.requester.name} class="size-5 text-2xs" />
                    Added by <span class="truncate font-medium text-gray-100">{track.requester.name}</span>
                </p>
            {/if}
        {:else}
            <h1 class={["font-display font-semibold", compact ? "text-2xl" : "text-3xl"]}>Nothing is playing</h1>
            <p class="text-sm text-gray-400">Search for a song to start the music.</p>
        {/if}
    </div>
</section>
