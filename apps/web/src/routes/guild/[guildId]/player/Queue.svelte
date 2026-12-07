<script lang="ts">
    import { sortable } from "#lib/attachments/sortable.ts";
    import Avatar from "#lib/components/ui/Avatar.svelte";
    import Button from "#lib/components/ui/Button.svelte";
    import Cover from "#lib/components/ui/Cover.svelte";
    import Dialog from "#lib/components/ui/Dialog.svelte";
    import FilterChip from "#lib/components/ui/FilterChip.svelte";
    import Input from "#lib/components/ui/Input.svelte";
    import ScrollRow from "#lib/components/ui/ScrollRow.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { formatCount, plural, time } from "#lib/format.ts";
    import * as music from "#lib/music/music.remote.ts";
    import { Debounced } from "#lib/reactive/debounced.svelte.ts";
    import { toast } from "#lib/toast.svelte.ts";
    import type { Person, QueueState, Track } from "@square/api-client";
    import { flushSync, type Component, type Snippet } from "svelte";
    import { cubicOut } from "svelte/easing";
    import { SvelteSet } from "svelte/reactivity";
    import { fade } from "svelte/transition";
    import MaterialSymbolsCloseRounded from "~icons/material-symbols/close-rounded";
    import MaterialSymbolsDragIndicator from "~icons/material-symbols/drag-indicator";
    import MaterialSymbolsPersonRemoveRounded from "~icons/material-symbols/person-remove-rounded";
    import MaterialSymbolsQueueMusicRounded from "~icons/material-symbols/queue-music-rounded";
    import MaterialSymbolsSearchRounded from "~icons/material-symbols/search-rounded";
    import MaterialSymbolsSwapVertRounded from "~icons/material-symbols/swap-vert-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";
    import AutoplayPicks from "./AutoplayPicks.svelte";
    import { control, locked, type Access } from "./player.ts";
    import Suggestions from "./Suggestions.svelte";
    import TrackRow from "./TrackRow.svelte";

    let {
        guild,
        queue,
        track: current,
        autoplay,
        access,
        cutLock,
    }: { guild: string; queue: QueueState; track: Track | null | undefined; autoplay: boolean; access: Access; cutLock: string | null } = $props();

    const lock = $derived(locked(access));

    let tracks = $derived<Track[]>(queue.tracks);

    // The drop already shows where rows land, so its reorder must not animate again (see `sortable`)
    let dropping = $state(false);
    async function reorder(from: number, to: number) {
        const moved = tracks[from];
        if (!moved) return;
        const next = [...tracks];
        next.splice(from, 1);
        next.splice(to, 0, moved);
        dropping = true;
        flushSync(() => (tracks = next));
        dropping = false;
        if (!(await control(music.moveTrack({ guild, index: from, identifier: moved.identifier, to })))) tracks = queue.tracks;
    }

    // The same song can be queued twice, hence which copy it is
    function keysOf(list: Track[]) {
        const seen: Record<string, number> = {};
        return list.map((track) => `${track.identifier}:${(seen[track.identifier] = (seen[track.identifier] ?? -1) + 1)}`);
    }
    const keys = $derived(keysOf(tracks));

    let lastKeys: string[] = [];
    let generation = 0;
    const order = $derived.by(() => {
        const before = new Map(lastKeys.map((key, i) => [key, i]));
        const kept = keys.filter((key) => before.has(key)).map((key) => before.get(key)!);
        const breaks = kept.filter((at, i) => i > 0 && at < kept[i - 1]).length;
        if (breaks && !dropping) generation += 1;
        lastKeys = keys;
        return generation;
    });

    let text = $state("");
    let who = $state<string | null>(null);
    const people = $derived.by(() => {
        const found: Record<string, Person & { count: number }> = {};
        for (const track of tracks) {
            if (!track.requester) continue;
            found[track.requester.id] ??= { ...track.requester, count: 0 };
            found[track.requester.id].count += 1;
        }
        return Object.values(found);
    });
    const person = $derived(people.some((p) => p.id === who) ? who : null);
    const FILTER_MS = 300;
    const filter = new Debounced(() => text.trim().toLocaleLowerCase(), FILTER_MS);
    const needle = $derived(filter.current);
    const filtering = $derived(!!needle || person !== null);
    const shown = $derived(
        tracks
            .map((track, index) => ({ track, index, key: keys[index] }))
            .filter(
                ({ track }) =>
                    (person === null || track.requester?.id === person) &&
                    (!needle || [track.title, track.author, track.requester?.name].some((field) => field?.toLocaleLowerCase().includes(needle))),
            ),
    );

    // No move animation on top: it pins leaving rows in place while the others slide over them
    function row(node: HTMLElement) {
        const height = node.offsetHeight;
        return {
            duration: 200,
            easing: cubicOut,
            css: (t: number) => `opacity: ${t}; height: ${t * height}px; overflow: hidden`,
        };
    }

    const busy = new SvelteSet<string>();
    async function run(key: string, action: () => ReturnType<typeof control>) {
        if (busy.has(key)) return;
        busy.add(key);
        await action();
        busy.delete(key);
    }

    let target = $state<Person | null>(null);
    let confirming = $state(false);
    let removing = $state(false);
    const theirs = $derived(target ? tracks.filter((track) => track.requester?.id === target!.id) : []);
    const theirLength = $derived(theirs.reduce((sum, track) => sum + (track.isStream ? 0 : track.lengthMs), 0));

    function askRemove(person: Person) {
        target = person;
        confirming = true;
    }

    async function removeTheirs() {
        if (!target) return;
        const person = target;
        const count = queue.total > tracks.length ? null : theirs.length;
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

    let whole = $state<"clear" | "reverse" | null>(null);
    let wholeOpen = $state(false);
    let wholeBusy = $state(false);
    const loadedLength = $derived(tracks.reduce((sum, track) => sum + (track.isStream ? 0 : track.lengthMs), 0));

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

    const queueMeta = $derived(
        queue.total ? `${plural(queue.total, "song")}${queue.total === tracks.length && loadedLength ? ` · ${time(loadedLength)}` : ""}` : "Empty",
    );

    const action = "flex size-8 items-center justify-center rounded-xl text-gray-300 transition-colors";
    const neutral = [action, "hover:bg-gray-700 hover:text-gray-50"];
</script>

{#snippet heading(id: string, Icon: Component, title: string, meta: string, actions?: Snippet)}
    <div class="flex min-h-10 items-center gap-2 px-2">
        <Icon aria-hidden="true" class="size-5 shrink-0 text-gray-400" />
        <h3 {id} class="shrink-0 font-display text-base font-semibold">{title}</h3>
        <span class="min-w-0 truncate font-mono text-xs text-gray-400">{meta}</span>
        {#if actions}<div class="ml-auto flex shrink-0 gap-1">{@render actions()}</div>{/if}
    </div>
{/snippet}

{#snippet queueActions()}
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

<div class="flex flex-col gap-6">
    <section aria-labelledby="queue-title" class="flex flex-col gap-1">
        {@render heading("queue-title", MaterialSymbolsQueueMusicRounded, "Queue", queueMeta, queue.total ? queueActions : undefined)}
        {#if tracks.length > 1}
            <div class="flex flex-col gap-2 px-2 pb-2">
                <Input
                    type="search"
                    icon={MaterialSymbolsSearchRounded}
                    placeholder="Find in the queue"
                    aria-label="Find in the queue"
                    bind:value={text}
                />
                {#if people.length > 1}
                    <ScrollRow role="radiogroup" aria-label="Added by">
                        <FilterChip checked={person === null} onclick={() => (who = null)}>Everyone</FilterChip>
                        {#each people as p (p.id)}
                            <FilterChip checked={person === p.id} onclick={() => (who = person === p.id ? null : p.id)} class="pl-1">
                                <Avatar src={p.avatarUrl} name={p.name} class="size-6 text-2xs" />{p.name}
                                <span class="font-mono opacity-60">{formatCount(p.count)}</span>
                            </FilterChip>
                        {/each}
                    </ScrollRow>
                {/if}
            </div>
        {/if}
        {#if tracks.length}
            {#key order}
                <ol
                    class="flex flex-col gap-1"
                    in:fade={{ duration: 200 }}
                    {@attach sortable({ onmove: reorder, disabled: () => filtering || !!lock })}
                >
                    {#each shown as { track, index, key } (key)}
                        {@const at = { guild, index, identifier: track.identifier }}
                        {@const removeLock = locked(access, { own: track.requester?.id === access.me })}
                        {@const pending = busy.has(`jump:${key}`) || busy.has(`remove:${key}`)}
                        <li
                            transition:row
                            data-sortable-index={index}
                            class={[
                                "group relative flex items-center gap-2 rounded-2xl p-2 transition-colors hover:bg-gray-800 data-dragging:z-10 data-dragging:bg-gray-700 data-dragging:shadow-xl data-dragging:shadow-black/50",
                                pending && "bg-gray-800",
                            ]}
                        >
                            <TrackRow
                                {track}
                                play={{
                                    onplay: () => run(`jump:${key}`, () => control(music.jumpToTrack(at))),
                                    lock,
                                    busy: busy.has(`jump:${key}`),
                                }}
                            >
                                {#snippet trailing()}
                                    <span class="relative flex h-8 shrink-0 items-center justify-end">
                                        <span
                                            class={[
                                                "pr-2 font-mono text-xs text-gray-400 transition-opacity duration-200 ease-out group-focus-within:opacity-0 group-hover:opacity-0 pointer-coarse:hidden",
                                                pending && "opacity-0",
                                            ]}
                                        >
                                            {track.isStream ? "Live" : time(track.lengthMs)}
                                        </span>
                                        <span
                                            class={[
                                                "absolute -inset-y-2 right-0 flex items-center gap-1 bg-linear-to-r from-transparent via-gray-800 via-40% to-gray-800 pl-12 transition-opacity duration-200 ease-out group-focus-within:pointer-events-auto group-focus-within:opacity-100 group-hover:pointer-events-auto group-hover:opacity-100 group-data-dragging:via-gray-700 group-data-dragging:to-gray-700 pointer-coarse:pointer-events-auto pointer-coarse:static pointer-coarse:bg-none pointer-coarse:pl-0 pointer-coarse:opacity-100",
                                                pending ? "pointer-events-auto opacity-100" : "pointer-events-none opacity-0",
                                            ]}
                                        >
                                            {#if track.requester}
                                                {@const requester = track.requester}
                                                <Tooltip content={lock ?? `Remove every song ${requester.name} added`}>
                                                    <button
                                                        type="button"
                                                        class={neutral}
                                                        disabled={pending || !!lock}
                                                        onclick={() => askRemove(requester)}
                                                    >
                                                        <MaterialSymbolsPersonRemoveRounded class="size-4" />
                                                    </button>
                                                </Tooltip>
                                            {/if}
                                            <Tooltip content={removeLock ?? "Remove"}>
                                                <button
                                                    type="button"
                                                    aria-busy={busy.has(`remove:${key}`)}
                                                    disabled={pending || !!removeLock}
                                                    class={[action, "hover:bg-red-400/10 hover:text-red-400"]}
                                                    onclick={() => run(`remove:${key}`, () => control(music.removeTrack(at), { announce: true }))}
                                                >
                                                    {#if busy.has(`remove:${key}`)}<SvgSpinners90RingWithBg
                                                            class="size-4 text-red-400"
                                                        />{:else}<MaterialSymbolsCloseRounded class="size-4" />{/if}
                                                </button>
                                            </Tooltip>
                                        </span>
                                    </span>
                                {/snippet}
                            </TrackRow>
                            <Tooltip content={lock ?? (filtering ? "Clear the search and filter to reorder" : null)}>
                                <button
                                    type="button"
                                    aria-label="Drag to reorder"
                                    data-drag-handle
                                    data-no-drag
                                    aria-disabled={filtering || !!lock}
                                    disabled={!!lock}
                                    class={[
                                        "flex h-12 w-8 shrink-0 touch-none items-center justify-center rounded-xl text-gray-400 transition-[color,opacity]",
                                        filtering || lock ? "cursor-default opacity-40" : "cursor-grab hover:text-gray-50 active:cursor-grabbing",
                                    ]}
                                >
                                    <MaterialSymbolsDragIndicator class="size-5" />
                                </button>
                            </Tooltip>
                        </li>
                    {/each}
                </ol>
            {/key}
            {#if filtering && !shown.length}
                <p class="px-2 text-sm text-gray-400">No songs in the queue match.</p>
            {/if}
            {#if queue.total > tracks.length}
                <p class="px-2 text-xs text-gray-400">
                    {filtering ? `Only the first ${tracks.length} songs are searched.` : `And ${formatCount(queue.total - tracks.length)} more.`}
                </p>
            {/if}
        {:else}
            <p class="px-2 pb-2 text-sm text-gray-400">Songs you add from search line up here.</p>
        {/if}
    </section>

    {#if autoplay}<AutoplayPicks {guild} picks={queue.autoplay} refreshAt={queue.autoplayRefreshAt} {access} {lock} {cutLock} />{/if}

    {#if current && !current.isStream}<Suggestions {guild} track={current} {access} {cutLock} />{/if}
</div>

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
                        {plural(theirs.length, "song")} in the queue{theirLength ? ` · ${time(theirLength)}` : ""}
                    </span>
                </div>
            </div>
            <ul class="flex flex-col gap-2">
                {#each theirs.slice(0, 5) as track, i (`${i}-${track.identifier}`)}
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
            {#if theirs.length > 5}<p class="text-xs text-gray-400">And {plural(theirs.length - 5, "more song")}.</p>{/if}
            {#if queue.total > tracks.length}
                <p class="text-xs text-gray-400">Songs past the first {tracks.length} in the queue are removed too.</p>
            {/if}
        </div>
    {/if}
    {#snippet footer()}
        <Button variant="ghost" disabled={removing} onclick={() => (confirming = false)}>Cancel</Button>
        <Button variant="danger" loading={removing} onclick={removeTheirs}>
            {removing ? "Removing…" : `Remove ${plural(theirs.length, "song")}`}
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
                    {#if queue.total === tracks.length && loadedLength}<span class="text-xs text-gray-400">{time(loadedLength)} of music</span>{/if}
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
