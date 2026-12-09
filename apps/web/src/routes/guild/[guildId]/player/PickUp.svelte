<script lang="ts">
    import Button from "#lib/components/ui/Button.svelte";
    import Cover from "#lib/components/ui/Cover.svelte";
    import Dialog from "#lib/components/ui/Dialog.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { now } from "#lib/discord/now.svelte.ts";
    import { plural, relative } from "#lib/format.ts";
    import * as music from "#lib/music/music.remote.ts";
    import type { SavedQueue } from "@square/api-client";
    import MaterialSymbolsHistoryRounded from "~icons/material-symbols/history-rounded";
    import MaterialSymbolsPlayArrowRounded from "~icons/material-symbols/play-arrow-rounded";
    import { control } from "./player.ts";

    // On the Browse home it's a card that opens the saved songs, and on their page it's the page's header
    let {
        guild,
        saved,
        queueLock,
        dj,
        ondone,
        onopen,
    }: {
        guild: string;
        saved: SavedQueue;
        queueLock: string | null;
        dj: boolean;
        ondone: () => void;
        onopen?: () => void;
    } = $props();

    const WHY: Record<SavedQueue["reason"], string> = {
        inactivity: "when nobody was listening",
        empty: "after everyone left",
        disconnected: "when Square got disconnected",
    };

    let busy = $state<"resume" | "clear" | null>(null);
    let confirming = $state(false);
    async function run(kind: "resume" | "clear") {
        busy = kind;
        const ok = await control(kind === "resume" ? music.resumeSavedQueue({ guild }) : music.clearSavedQueue({ guild }), { announce: true });
        busy = null;
        confirming = false;
        if (ok) ondone();
    }

    const title = $derived(`${plural(saved.total, "song")} left ${WHY[saved.reason]}`);
    const tiles = $derived(saved.preview.length ? saved.preview.slice(0, 4) : [undefined]);
    function span(index: number) {
        if (tiles.length === 1) return "col-span-2 row-span-2";
        if (tiles.length === 2 || (tiles.length === 3 && index === 0)) return "row-span-2";
    }
    const shown = $derived(saved.preview.slice(0, 3).map((track) => track.title));
    const rest = $derived(saved.total - shown.length);
    // The shared clock ticks once a minute, so a save from the last few seconds can be newer than it
    const ago = $derived(relative(saved.savedAt, Math.max(now.current, saved.savedAt)));
</script>

<section
    aria-labelledby={onopen ? "pick-up-title" : "browse-page-title"}
    class={[
        "group relative flex flex-col gap-4 rounded-3xl bg-white/5 p-4 @md:flex-row @md:items-center",
        onopen && "transition-colors hover:bg-white/10",
    ]}
>
    <div
        aria-hidden="true"
        class={[
            "grid size-24 shrink-0 grid-cols-2 grid-rows-2 overflow-clip rounded-2xl",
            onopen && "transition-transform duration-300 ease-out group-hover:scale-108 motion-reduce:transition-none",
        ]}
    >
        {#each tiles as track, i (i)}
            <Cover src={track?.artworkUrl} class={["size-full", span(i)]} />
        {/each}
    </div>
    <div class="flex min-w-0 flex-1 flex-col gap-1">
        <span class="flex items-center gap-1.5 text-xs font-semibold text-accent">
            <MaterialSymbolsHistoryRounded class="size-4" />Pick up where you left off
        </span>
        {#if onopen}
            <!-- The title's button stretches over the whole card, and the action buttons sit above it -->
            <h3 id="pick-up-title" class="font-display text-lg font-semibold">
                <button
                    type="button"
                    class="text-left outline-none after:absolute after:inset-0 after:rounded-3xl focus-visible:after:ring-2 focus-visible:after:ring-accent/60"
                    onclick={onopen}
                >
                    {title}
                </button>
            </h3>
        {:else}
            <h2 id="browse-page-title" class="font-display text-2xl font-semibold">{title}</h2>
        {/if}
        <p class="truncate text-sm text-gray-400">
            {#if onopen}{shown.join(", ")}{rest > 0 ? ` and ${plural(rest, "more", "more")}` : ""} ·{/if}
            Saved {ago}, kept for a week
        </p>
    </div>
    <span class="relative z-10 flex shrink-0 gap-2">
        <Tooltip content={queueLock}>
            <Button variant="primary" loading={busy === "resume"} disabled={!!queueLock || !!busy} onclick={() => run("resume")}>
                {#if busy !== "resume"}<MaterialSymbolsPlayArrowRounded />{/if}Resume all
            </Button>
        </Tooltip>
        <Tooltip content={dj ? null : "Only a DJ can do that"}>
            <Button variant="ghost" disabled={!dj || !!busy} onclick={() => (confirming = true)}>Clear</Button>
        </Tooltip>
    </span>
</section>

<Dialog
    bind:open={() => confirming, (next) => busy !== "clear" && (confirming = next)}
    title="Clear the saved songs?"
    description="They won't come back. The queue playing now stays as it is."
    dismissable={busy !== "clear"}
>
    <p class="text-sm text-gray-400">{title}, {ago}.</p>
    {#snippet footer()}
        <Button variant="ghost" disabled={busy === "clear"} onclick={() => (confirming = false)}>Cancel</Button>
        <Button variant="danger" loading={busy === "clear"} onclick={() => run("clear")}>
            {busy === "clear" ? "Clearing…" : `Clear ${plural(saved.total, "song")}`}
        </Button>
    {/snippet}
</Dialog>
