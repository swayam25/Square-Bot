<script lang="ts">
    import Avatar from "#lib/components/ui/Avatar.svelte";
    import Chip from "#lib/components/ui/Chip.svelte";
    import OverlayScrollbar from "#lib/components/ui/OverlayScrollbar.svelte";
    import Popup from "#lib/components/ui/Popup.svelte";
    import { formatCount } from "#lib/format.ts";
    import { mobile } from "#lib/media.ts";
    import { page } from "$app/state";
    import type { Person } from "@square/api-client";

    let { listeners, count }: { listeners: Person[]; count: number } = $props();

    let open = $state(false);
    let list = $state<HTMLElement>();
    const STACK = 3;
    // Matches the bot's LISTENER_LIMIT, which already caps what it sends
    const SHOWN = 100;
    const me = $derived(page.data.user?.id);
</script>

{#if count}
    <Popup
        bind:open
        title="Listening now"
        contentClass="w-80"
        triggerClass="ripple flex h-10 min-w-0 shrink-0 items-center gap-2 pr-3 pl-1.5 text-sm font-semibold outline-none transition-colors hover:bg-white/10 focus-visible:ring-2 focus-visible:ring-accent/60 focus-visible:ring-inset"
    >
        {#snippet trigger()}
            <span class="flex shrink-0 -space-x-2">
                {#each listeners.slice(0, STACK) as person, i (person.id)}
                    <Avatar
                        src={person.avatarUrl}
                        name={person.name}
                        class={["size-7 text-xs", i < Math.min(listeners.length, STACK) - 1 && "stack-bite"]}
                    />
                {/each}
            </span>
            <span class="truncate tabular-nums">{formatCount(count)}<span class="sr-only"> listening</span></span>
        {/snippet}
        <p class="px-2 pt-1 pb-2 text-xs text-gray-400">{formatCount(count)} {count === 1 ? "person" : "people"} in Square's voice channel</p>
        <div class="relative">
            <ul bind:this={list} class={["flex flex-col", !mobile.current && "-mr-2 max-h-80 overflow-y-auto overscroll-contain pr-2"]}>
                {#each listeners.slice(0, SHOWN) as person (person.id)}
                    <li class="flex h-12 shrink-0 items-center gap-4 px-2">
                        <Avatar src={person.avatarUrl} name={person.name} class="size-8 text-xs" />
                        <span class="min-w-0 flex-1 truncate text-sm font-medium">{person.name}</span>
                        {#if person.id === me}<Chip tone="accent">You</Chip>{/if}
                    </li>
                {/each}
                {#if count > Math.min(listeners.length, SHOWN)}
                    <li class="px-2 py-3 text-xs text-gray-400">And {formatCount(count - Math.min(listeners.length, SHOWN))} more.</li>
                {/if}
            </ul>
            <OverlayScrollbar viewport={list} />
        </div>
    </Popup>
{/if}

<style>
    :global(.stack-bite) {
        mask-image: radial-gradient(circle 1rem at calc(100% + 0.375rem) 50%, transparent 98%, #000);
    }
</style>
