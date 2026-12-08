<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Avatar from "#lib/components/ui/Avatar.svelte";
    import Button from "#lib/components/ui/Button.svelte";
    import Cover from "#lib/components/ui/Cover.svelte";
    import Dialog from "#lib/components/ui/Dialog.svelte";
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import FilterChip from "#lib/components/ui/FilterChip.svelte";
    import Input from "#lib/components/ui/Input.svelte";
    import OverlayScrollbar from "#lib/components/ui/OverlayScrollbar.svelte";
    import Popup from "#lib/components/ui/Popup.svelte";
    import ScrollRow from "#lib/components/ui/ScrollRow.svelte";
    import { focusRing, menuNote, menuRow } from "#lib/components/ui/styles.ts";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { formatCount, plural, time } from "#lib/format.ts";
    import { mobile } from "#lib/media.ts";
    import * as music from "#lib/music/music.remote.ts";
    import { Debounced } from "#lib/reactive/debounced.svelte.ts";
    import { toast } from "#lib/toast.svelte.ts";
    import type { Person, QueueState, Track } from "@square/api-client";
    import { untrack, type Component, type Snippet } from "svelte";
    import MaterialSymbolsArrowForwardRounded from "~icons/material-symbols/arrow-forward-rounded";
    import MaterialSymbolsCloseRounded from "~icons/material-symbols/close-rounded";
    import MaterialSymbolsPersonRemoveRounded from "~icons/material-symbols/person-remove-rounded";
    import MaterialSymbolsQueueMusicRounded from "~icons/material-symbols/queue-music-rounded";
    import MaterialSymbolsSearchRounded from "~icons/material-symbols/search-rounded";
    import MaterialSymbolsSwapVertRounded from "~icons/material-symbols/swap-vert-rounded";
    import MaterialSymbolsVerticalAlignBottomRounded from "~icons/material-symbols/vertical-align-bottom-rounded";
    import MaterialSymbolsVerticalAlignTopRounded from "~icons/material-symbols/vertical-align-top-rounded";
    import AutoplayPicks from "./AutoplayPicks.svelte";
    import { control, locked, relocate, type Access, type QueueEntry } from "./player.ts";
    import QueueList from "./QueueList.svelte";

    let {
        guild,
        queue,
        access,
        autoplay,
        cutLock,
        contain,
    }: {
        guild: string;
        queue: QueueState;
        access: Access;
        autoplay: boolean;
        cutLock: string | null;
        contain: string;
    } = $props();

    const lock = $derived(locked(access));
    const lengthOf = (list: Track[]) => list.reduce((sum, track) => sum + (track.isStream ? 0 : track.lengthMs), 0);

    const tracks = $derived(queue.tracks);
    const FILTER_MS = 300;

    let text = $state("");
    let who = $state<Person | null>(null);
    let scroller = $state<HTMLElement | null>(null);

    const requesters = $derived(queue.total ? music.queueRequesters({ guild }) : null);
    const people = $derived(requesters?.current?.people ?? []);
    const peopleTotal = $derived(requesters?.current?.total ?? 0);

    const filter = new Debounced(() => text.trim(), FILTER_MS);
    const person = $derived(who && people.some((p) => p.person.id === who!.id) ? who : null);

    let target = $state<Person | null>(null);
    let confirming = $state(false);
    let removing = $state(false);
    const PREVIEW = 5;
    const preview = $derived(target ? music.queuePage({ guild, offset: 0, limit: PREVIEW, requester: target.id }) : null);
    const theirs = $derived(preview?.current?.entries.map((entry) => entry.track) ?? []);
    const theirCount = $derived(preview?.current?.matched ?? null);
    const theirLength = $derived(theirCount === theirs.length ? lengthOf(theirs) : 0);

    // Both come from the bot, which only knows the whole queue, so every push reads them again
    let seen: QueueState | undefined;
    $effect(() => {
        const next = queue;
        if (seen && seen !== next) {
            untrack(() => {
                void requesters?.refresh();
                void preview?.refresh();
            });
        }
        seen = next;
    });

    function askRemove(person: Person) {
        target = person;
        confirming = true;
    }

    async function removeTheirs() {
        if (!target) return;
        const person = target;
        const count = theirCount;
        removing = true;
        const ok = await control(music.removeRequesterTracks({ guild, userId: person.id }));
        removing = false;
        if (!ok) return;
        confirming = false;
        toast.success(`Removed ${person.name}'s songs`, {
            description: count === null ? "Their songs left the queue" : `${plural(count, "song")} left the queue`,
            person,
        });
    }

    const PICK_SHOWN = 6;
    let picking = $state(false);
    let pickList = $state<HTMLElement>();
    let pickText = $state("");
    const pickFilter = new Debounced(() => pickText.trim(), FILTER_MS);
    const pickSearch = $derived(picking && pickFilter.current ? music.queueRequesters({ guild, q: pickFilter.current }) : null);
    const picked = $derived(pickSearch ? (pickSearch.current?.people ?? []) : people.slice(0, PICK_SHOWN));

    let moving = $state<QueueEntry | null>(null);
    let moveOpen = $state(false);
    let position = $state<number | null>(null);
    let moveBusy = $state(false);
    const positionError = $derived(
        position === null || !Number.isInteger(position) || position < 1 || position > queue.total
            ? `Pick a number from 1 to ${formatCount(queue.total)}`
            : undefined,
    );

    function askMove(entry: QueueEntry) {
        moving = entry;
        position = entry.index + 1;
        moveOpen = true;
    }
    $effect(() => {
        const live = tracks.map((track, index) => ({ index, track }));
        untrack(() => {
            if (moveOpen && moving && !moveBusy) moving = relocate(moving, live);
        });
    });

    // 0-based spot the song ends up in, once the number is valid
    const landing = $derived(position !== null && !positionError ? position - 1 : null);

    // Its neighbours there, as indexes in the queue as it is now: the song leaves its own spot first
    const around = $derived.by(() => {
        if (!moving || landing === null) return null;
        const from = moving.index;
        const now = (i: number) => (i >= from ? i + 1 : i);
        return { above: landing > 0 ? now(landing - 1) : null, below: landing < queue.total - 1 ? now(landing) : null };
    });
    const unloaded = $derived(around ? [around.above, around.below].filter((i): i is number => i !== null && i >= tracks.length) : []);
    const aroundPage = $derived(
        unloaded.length ? music.queuePage({ guild, offset: Math.min(...unloaded), limit: Math.max(...unloaded) - Math.min(...unloaded) + 1 }) : null,
    );
    // undefined while its page loads
    function songAt(index: number | null): Track | null | undefined {
        if (index === null) return null;
        if (index < tracks.length) return tracks[index];
        return aroundPage?.current?.entries.find((entry) => entry.index === index)?.track;
    }

    async function move() {
        if (!moving || moveBusy || landing === null || landing === moving.index) return;
        moveBusy = true;
        const ok = await control(music.moveTrack({ guild, index: moving.index, identifier: moving.track.identifier, to: landing }));
        moveBusy = false;
        if (ok) moveOpen = false;
    }

    let whole = $state<"clear" | "reverse" | null>(null);
    let wholeOpen = $state(false);
    let wholeBusy = $state(false);
    // Only known once the live queue holds every song
    const length = $derived(queue.total === tracks.length ? lengthOf(tracks) : 0);

    function askWhole(kind: "clear" | "reverse") {
        whole = kind;
        wholeOpen = true;
    }

    async function runWhole() {
        if (!whole) return;
        wholeBusy = true;
        const clear = whole === "clear";
        const ok = await control(clear ? music.clearQueue({ guild }) : music.reverseQueue({ guild }), { announce: clear });
        wholeBusy = false;
        if (ok) wholeOpen = false;
    }

    const queueMeta = $derived(queue.total ? `${plural(queue.total, "song")}${length ? ` · ${time(length)}` : ""}` : "Empty");
</script>

{#snippet heading(id: string, Icon: Component, title: string, meta: string, actions?: Snippet)}
    <div class="flex min-h-10 items-center gap-2 px-2">
        <Icon aria-hidden="true" class="size-5 shrink-0 text-gray-400" />
        <h3 {id} class="shrink-0 font-display text-base font-semibold">{title}</h3>
        <span class="min-w-0 truncate font-mono text-xs text-gray-400">{meta}</span>
        {#if actions}<div class="ml-auto flex shrink-0 gap-1">{@render actions()}</div>{/if}
    </div>
{/snippet}

{#snippet filters()}
    <div class="flex flex-col gap-2">
        <Input type="search" icon={MaterialSymbolsSearchRounded} placeholder="Find in the queue" aria-label="Find in the queue" bind:value={text} />
        {#if people.length > 1}
            <ScrollRow role="radiogroup" aria-label="Added by">
                <FilterChip checked={person === null} onclick={() => (who = null)}>Everyone</FilterChip>
                {#each people as { person: p, count } (p.id)}
                    <FilterChip checked={person?.id === p.id} onclick={() => (who = person?.id === p.id ? null : p)} class="pl-1">
                        <Avatar src={p.avatarUrl} name={p.name} class="size-6 text-2xs" />{p.name}
                        <span class="font-mono opacity-60">{formatCount(count)}</span>
                    </FilterChip>
                {/each}
            </ScrollRow>
        {/if}
    </div>
{/snippet}

{#snippet picks()}
    <div class="pt-6">
        <AutoplayPicks {guild} picks={queue.autoplay} refreshAt={queue.autoplayRefreshAt} {access} {lock} {cutLock} />
    </div>
{/snippet}

{#snippet queueActions()}
    <Tooltip content={lock ?? (people.length ? "Remove someone's songs" : "No songs here were added by someone")}>
        <Popup
            bind:open={
                () => picking,
                (next) => {
                    picking = next;
                    if (!next) pickText = "";
                }
            }
            title="Remove someone's songs"
            contentClass="w-72"
            disabled={!!lock || !people.length}
            triggerClass={[
                "ripple inline-flex size-12 shrink-0 items-center justify-center rounded-control-lg font-medium text-gray-400 transition-colors hover:bg-gray-800 hover:text-gray-100 disabled:pointer-events-none disabled:opacity-50 md:size-10 md:rounded-2xl [&_svg]:size-5.5 md:[&_svg]:size-5",
                focusRing,
            ]}
        >
            {#snippet trigger()}
                <MaterialSymbolsPersonRemoveRounded aria-hidden="true" /><span class="sr-only">Remove someone's songs</span>
            {/snippet}
            {#if peopleTotal > PICK_SHOWN}
                <div class="pb-2">
                    <Input
                        type="search"
                        icon={MaterialSymbolsSearchRounded}
                        placeholder="Find someone"
                        aria-label="Find someone"
                        bind:value={pickText}
                    />
                </div>
            {/if}
            <div class="relative">
                <div
                    bind:this={pickList}
                    class={[
                        "flex flex-col transition-opacity",
                        pickSearch?.loading && "opacity-50",
                        !mobile.current && "-mr-2 max-h-72 overflow-y-auto overscroll-contain pr-2",
                    ]}
                >
                    {#each picked as { person: p, count } (p.id)}
                        <button
                            type="button"
                            class={menuRow}
                            {@attach ripple}
                            onclick={() => {
                                picking = false;
                                pickText = "";
                                askRemove(p);
                            }}
                        >
                            <Avatar src={p.avatarUrl} name={p.name} class="size-6 text-2xs" />
                            <span class="min-w-0 flex-1 truncate text-left">{p.name}</span>
                            <span class="font-mono text-xs text-gray-400">{plural(count, "song")}</span>
                        </button>
                    {/each}
                </div>
                <OverlayScrollbar viewport={pickList} />
            </div>
            {#if pickSearch?.current && !picked.length}
                <p class={menuNote}>Nobody who added songs matches.</p>
            {:else if !pickSearch && peopleTotal > PICK_SHOWN}
                <p class={menuNote}>{formatCount(peopleTotal - PICK_SHOWN)} more. Search to find them.</p>
            {/if}
        </Popup>
    </Tooltip>
    <Tooltip content={lock ?? (queue.total < 2 ? "Needs two songs or more" : "Reverse the queue")}>
        <Button variant="ghost" icon disabled={!!lock || queue.total < 2} onclick={() => askWhole("reverse")}>
            <MaterialSymbolsSwapVertRounded />
        </Button>
    </Tooltip>
    <Tooltip content={lock ?? "Clear the queue"}>
        <Button variant="ghost" icon disabled={!!lock} onclick={() => askWhole("clear")}>
            <MaterialSymbolsCloseRounded />
        </Button>
    </Tooltip>
{/snippet}

<section aria-labelledby="queue-title" class="flex min-h-0 flex-1 flex-col">
    <div class="flex shrink-0 flex-col gap-1 px-2 pt-1 md:px-4">
        {@render heading("queue-title", MaterialSymbolsQueueMusicRounded, "Queue", queueMeta, queue.total ? queueActions : undefined)}
        {#if queue.total > 1}<div class="px-2 pb-2">{@render filters()}</div>{/if}
    </div>
    <div class="relative min-h-0 flex-1">
        <div bind:this={scroller} class={["size-full overflow-y-auto px-2 pb-6 md:px-4", contain]}>
            <!-- A full-height column, so the empty state centers in the panel -->
            <div class="flex min-h-full flex-col">
                {#if tracks.length}
                    <QueueList
                        {guild}
                        {queue}
                        {access}
                        needle={filter.current}
                        {person}
                        root={scroller}
                        end={autoplay ? picks : undefined}
                        onmove={askMove}
                        onremoveperson={askRemove}
                    />
                {:else if autoplay && queue.autoplay.length}
                    <p class="px-2 pb-2 text-sm text-gray-400">Nothing queued, so autoplay's picks play next.</p>
                    {@render picks()}
                {:else}
                    <EmptyState icon={MaterialSymbolsQueueMusicRounded} title="Nothing queued yet" text="Songs you add from search line up here" />
                {/if}
            </div>
        </div>
        <OverlayScrollbar viewport={scroller} inset={16} />
    </div>
</section>

<Dialog
    bind:open={() => confirming, (next) => !removing && (confirming = next)}
    title="Remove {target ? target.name + "'s" : 'their'} songs?"
    dismissable={!removing}
>
    {#if target}
        <div class="flex flex-col gap-4 text-sm">
            <div class="flex items-center gap-4 rounded-2xl bg-gray-800 p-4">
                <Avatar src={target.avatarUrl} name={target.name} class="size-12 text-lg" />
                <div class="flex min-w-0 flex-col">
                    <span class="truncate font-semibold">{target.name}</span>
                    <span class="text-xs text-gray-400">
                        {#if theirCount === null}<span class="inline-block h-3 w-24 skeleton rounded-md align-middle"></span>{:else}{plural(
                                theirCount,
                                "song",
                            )} in the queue{theirLength ? ` · ${time(theirLength)}` : ""}{/if}
                    </span>
                </div>
            </div>
            <ul class="flex flex-col gap-2">
                {#each theirs as track, i (`${i}-${track.identifier}`)}
                    <li class="flex items-center gap-4">
                        <Cover src={track.artworkUrl} class="size-10 rounded-xl" />
                        <span class="flex min-w-0 flex-1 flex-col">
                            <span class="truncate font-medium">{track.title}</span>
                            <span class="truncate text-xs text-gray-400">{track.author}</span>
                        </span>
                        <span class="shrink-0 font-mono text-xs text-gray-400">{track.isStream ? "Live" : time(track.lengthMs)}</span>
                    </li>
                {/each}
            </ul>
            {#if theirCount !== null && theirCount > theirs.length}
                <p class="text-xs text-gray-400">And {plural(theirCount - theirs.length, "more song")}.</p>
            {/if}
        </div>
    {/if}
    {#snippet footer()}
        <Button variant="ghost" disabled={removing} onclick={() => (confirming = false)}>Cancel</Button>
        <Button variant="danger" loading={removing} onclick={removeTheirs}>
            {removing ? "Removing…" : theirCount === null ? "Remove their songs" : `Remove ${plural(theirCount, "song")}`}
        </Button>
    {/snippet}
</Dialog>

<Dialog
    bind:open={() => wholeOpen, (next) => !wholeBusy && (wholeOpen = next)}
    title={whole === "clear" ? "Clear the queue?" : "Reverse the queue?"}
    dismissable={!wholeBusy}
>
    <div class="flex flex-col gap-4 text-sm">
        {#if whole === "clear"}
            <div class="flex items-center gap-4 rounded-2xl bg-gray-800 p-4">
                <span class="flex shrink-0 -space-x-4">
                    {#each tracks.slice(0, 4) as track, i (`${i}-${track.identifier}`)}
                        <Cover src={track.artworkUrl} class="size-10 rounded-xl ring-2 ring-gray-800" />
                    {/each}
                </span>
                <span class="flex min-w-0 flex-col">
                    <span class="font-semibold">{plural(queue.total, "song")}</span>
                    {#if length}<span class="text-xs text-gray-400">{time(length)} of music</span>{/if}
                </span>
            </div>
            <p class="text-gray-400">Every song in the queue goes, whoever added it. What's playing now keeps playing.</p>
        {:else if whole === "reverse" && tracks.length}
            {@const first = tracks[0]}
            {@const last = queue.total === tracks.length ? tracks.at(-1) : null}
            <p class="text-gray-400">The queue plays in the opposite order, so the last song comes up next.</p>
            <div class="flex flex-col gap-2 rounded-2xl bg-gray-800 p-4">
                {#if last}
                    <span class="text-2xs font-semibold tracking-wider text-accent uppercase">Up next after this</span>
                    <span class="flex items-center gap-4">
                        <Cover src={last.artworkUrl} class="size-10 rounded-xl" />
                        <span class="flex min-w-0 flex-col">
                            <span class="truncate font-medium">{last.title}</span>
                            <span class="truncate text-xs text-gray-400">{last.author}</span>
                        </span>
                    </span>
                {/if}
                <span class="text-2xs font-semibold tracking-wider text-gray-400 uppercase">Moves to the end</span>
                <span class="flex items-center gap-4">
                    <Cover src={first.artworkUrl} class="size-10 rounded-xl" />
                    <span class="flex min-w-0 flex-col">
                        <span class="truncate font-medium">{first.title}</span>
                        <span class="truncate text-xs text-gray-400">{first.author}</span>
                    </span>
                </span>
            </div>
        {/if}
    </div>
    {#snippet footer()}
        <Button variant="ghost" disabled={wholeBusy} onclick={() => (wholeOpen = false)}>Cancel</Button>
        {#if whole === "clear"}
            <Button variant="danger" loading={wholeBusy} onclick={runWhole}>{wholeBusy ? "Clearing…" : "Clear the queue"}</Button>
        {:else}
            <Button variant="primary" loading={wholeBusy} onclick={runWhole}>{wholeBusy ? "Reversing…" : "Reverse"}</Button>
        {/if}
    {/snippet}
</Dialog>

{#snippet spot(track: Track | null | undefined, at: number)}
    <div class="flex h-12 items-center gap-4 px-2">
        {#if track}
            <Cover src={track.artworkUrl} class="size-10 rounded-xl" />
            <span class="flex min-w-0 flex-1 flex-col">
                <span class="truncate font-medium">{track.title}</span>
                <span class="truncate text-xs text-gray-400">{track.author}</span>
            </span>
        {:else if aroundPage?.error}
            <span class="flex-1 text-xs text-gray-400">Couldn't load this song</span>
        {:else}
            <span class="size-10 shrink-0 skeleton rounded-xl"></span>
            <span class="flex flex-1 flex-col gap-2">
                <span class="h-3 w-32 skeleton rounded-md"></span>
                <span class="h-3 w-20 skeleton rounded-md"></span>
            </span>
        {/if}
        <span class="shrink-0 font-mono text-xs text-gray-400">#{formatCount(at)}</span>
    </div>
{/snippet}

{#snippet edge(Icon: Component, text: string)}
    <div class="flex h-12 items-center gap-4 px-2 text-xs text-gray-400">
        <span class="flex size-10 shrink-0 items-center justify-center"><Icon aria-hidden="true" class="size-5" /></span>{text}
    </div>
{/snippet}

<Dialog bind:open={() => moveOpen, (next) => !moveBusy && (moveOpen = next)} title="Move this song" dismissable={!moveBusy}>
    {#if moving}
        <div class="flex flex-col gap-4 text-sm">
            <div class="flex flex-col gap-2">
                <span class="font-medium">New position</span>
                <!-- The field gets its own row on phones, where the buttons beside it squeezed the number out of view -->
                <div class="grid grid-cols-2 items-start gap-2 sm:flex">
                    <Input
                        type="number"
                        min={1}
                        max={queue.total}
                        aria-label="New position"
                        class="col-span-2 min-w-0 sm:flex-1"
                        bind:value={position}
                        error={positionError}
                        onkeydown={(event) => event.key === "Enter" && move()}
                    />
                    <Tooltip content={position === 1 ? "Already at the top" : null} class="max-sm:*:flex-1">
                        <Button variant="secondary" disabled={moveBusy || position === 1} onclick={() => (position = 1)}>
                            <MaterialSymbolsVerticalAlignTopRounded />Top
                        </Button>
                    </Tooltip>
                    <Tooltip content={position === queue.total ? "Already at the bottom" : null} class="max-sm:*:flex-1">
                        <Button variant="secondary" disabled={moveBusy || position === queue.total} onclick={() => (position = queue.total)}>
                            <MaterialSymbolsVerticalAlignBottomRounded />Bottom
                        </Button>
                    </Tooltip>
                </div>
            </div>
            {#if landing !== null && around}
                <div class="flex flex-col gap-2">
                    <span class="font-medium">Where it lands</span>
                    {#key landing}
                        <div class="flex animate-fade-in flex-col gap-2 rounded-2xl bg-gray-800 p-2">
                            {#if around.above === null}
                                {@render edge(MaterialSymbolsVerticalAlignTopRounded, "Top of the queue, plays next")}
                            {:else}
                                {@render spot(songAt(around.above), landing)}
                            {/if}
                            <div class="flex h-14 items-center gap-4 rounded-lg bg-gray-700 px-2">
                                <Cover src={moving.track.artworkUrl} class="size-10 rounded-xl" />
                                <span class="flex min-w-0 flex-1 flex-col">
                                    <span class="truncate font-semibold">{moving.track.title}</span>
                                    <span class="truncate text-xs text-gray-400">{moving.track.author}</span>
                                </span>
                                <span class="flex shrink-0 items-center gap-1 font-mono text-xs">
                                    {#if landing !== moving.index}
                                        <span class="text-gray-400">#{formatCount(moving.index + 1)}</span>
                                        <MaterialSymbolsArrowForwardRounded aria-hidden="true" class="size-4 text-gray-400" />
                                    {/if}
                                    <span class="font-semibold text-accent">#{formatCount(landing + 1)}</span>
                                </span>
                            </div>
                            {#if around.below === null}
                                {@render edge(
                                    MaterialSymbolsVerticalAlignBottomRounded,
                                    autoplay ? "End of the queue, autoplay's picks follow" : "End of the queue",
                                )}
                            {:else}
                                {@render spot(songAt(around.below), landing + 2)}
                            {/if}
                        </div>
                    {/key}
                </div>
            {/if}
        </div>
    {/if}
    {#snippet footer()}
        <Button variant="ghost" disabled={moveBusy} onclick={() => (moveOpen = false)}>Cancel</Button>
        <Button variant="primary" loading={moveBusy} disabled={landing === null || landing === moving?.index} onclick={move}>
            {moveBusy ? "Moving…" : landing === null || landing === moving?.index ? "Move" : `Move to #${formatCount(landing + 1)}`}
        </Button>
    {/snippet}
</Dialog>
