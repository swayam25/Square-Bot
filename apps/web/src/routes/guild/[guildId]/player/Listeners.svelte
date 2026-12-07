<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Avatar from "#lib/components/ui/Avatar.svelte";
    import Chip from "#lib/components/ui/Chip.svelte";
    import Dialog from "#lib/components/ui/Dialog.svelte";
    import { formatCount } from "#lib/format.ts";
    import { page } from "$app/state";
    import type { Person } from "@square/api-client";
    import MaterialSymbolsHeadphonesRounded from "~icons/material-symbols/headphones-rounded";

    let { listeners, count }: { listeners: Person[]; count: number } = $props();

    let open = $state(false);
    const STACK = 3;
    // Matches the bot's LISTENER_LIMIT, which already caps what it sends
    const SHOWN = 100;
    const me = $derived(page.data.user?.id);
    const label = $derived(`${formatCount(count)} listening`);
</script>

{#if count}
    <button
        type="button"
        aria-haspopup="dialog"
        aria-label="{label}, see who"
        class="ripple flex h-8 min-w-0 shrink-0 items-center gap-1.5 rounded-xl pr-2.5 pl-1 text-sm font-semibold transition-colors hover:bg-white/10"
        {@attach ripple}
        onclick={() => (open = true)}
    >
        <span class="flex shrink-0 -space-x-1.5">
            {#each listeners.slice(0, STACK) as person, i (person.id)}
                <Avatar
                    src={person.avatarUrl}
                    name={person.name}
                    class={["size-6 text-2xs", i < Math.min(listeners.length, STACK) - 1 && "stack-bite"]}
                />
            {/each}
        </span>
        <MaterialSymbolsHeadphonesRounded class="size-4 shrink-0 text-gray-400" />
        <span class="truncate tabular-nums">{formatCount(count)}</span>
    </button>
{/if}

<Dialog
    bind:open
    title="Listening now"
    description={count ? `${formatCount(count)} ${count === 1 ? "person" : "people"} in Square's voice channel` : "Nobody is in the voice channel"}
>
    <ul class="flex flex-col gap-1">
        {#each listeners.slice(0, SHOWN) as person (person.id)}
            <li class="flex h-14 items-center gap-4 rounded-2xl px-2">
                <Avatar src={person.avatarUrl} name={person.name} class="size-10 text-sm" />
                <span class="min-w-0 flex-1 truncate font-medium">{person.name}</span>
                {#if person.id === me}<Chip tone="accent">You</Chip>{/if}
            </li>
        {/each}
    </ul>
    {#if count > Math.min(listeners.length, SHOWN)}
        <p class="px-2 text-sm text-gray-400">And {formatCount(count - Math.min(listeners.length, SHOWN))} more.</p>
    {/if}
</Dialog>

<style>
    :global(.stack-bite) {
        mask-image: radial-gradient(circle 0.875rem at calc(100% + 0.375rem) 50%, transparent 98%, #000);
    }
</style>
