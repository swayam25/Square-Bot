<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import { sortable } from "#lib/attachments/sortable.ts";
    import { visible } from "#lib/attachments/visible.ts";
    import Avatar from "#lib/components/ui/Avatar.svelte";
    import Button from "#lib/components/ui/Button.svelte";
    import Cover from "#lib/components/ui/Cover.svelte";
    import Drawer from "#lib/components/ui/Drawer.svelte";
    import { sheetItem } from "#lib/components/ui/styles.ts";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { formatCount, time } from "#lib/format.ts";
    import { mobile } from "#lib/media.ts";
    import * as music from "#lib/music/music.remote.ts";
    import type { Person, QueueState } from "@square/api-client";
    import { flushSync, untrack, type Component, type Snippet } from "svelte";
    import { cubicOut } from "svelte/easing";
    import { SvelteSet } from "svelte/reactivity";
    import { fade } from "svelte/transition";
    import MaterialSymbolsCloseRounded from "~icons/material-symbols/close-rounded";
    import MaterialSymbolsDragIndicator from "~icons/material-symbols/drag-indicator";
    import MaterialSymbolsLowPriorityRounded from "~icons/material-symbols/low-priority-rounded";
    import MaterialSymbolsMoreVertRounded from "~icons/material-symbols/more-vert-rounded";
    import MaterialSymbolsPersonRemoveRounded from "~icons/material-symbols/person-remove-rounded";
    import MaterialSymbolsPlayArrowRounded from "~icons/material-symbols/play-arrow-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";
    import { control, locked, relocate, type Access, type QueueEntry } from "./player.ts";
    import TrackRow from "./TrackRow.svelte";
    import TrackSkeleton from "./TrackSkeleton.svelte";

    let {
        guild,
        queue,
        access,
        needle,
        person,
        root,
        end,
        onmove,
        onremoveperson,
    }: {
        guild: string;
        queue: QueueState;
        access: Access;
        needle: string;
        person: Person | null;
        // The list's scroller, which decides which rows are near enough to build in full
        root: HTMLElement | null;
        end?: Snippet;
        onmove: (entry: QueueEntry) => void;
        onremoveperson: (person: Person) => void;
    } = $props();

    const lock = $derived(locked(access));

    // A full row mounts five tooltips, so only rows near the view build controls. The rest are same-size plain copies, keeping drag and scroll height.
    const near = new SvelteSet<string>();
    let observer = $state<IntersectionObserver>();
    $effect(() => {
        if (!root) return;
        const io = new IntersectionObserver(
            (seen) => {
                for (const entry of seen) {
                    const key = (entry.target as HTMLElement).dataset.key!;
                    if (entry.isIntersecting) near.add(key);
                    else near.delete(key);
                }
            },
            { root, rootMargin: "600px 0px" },
        );
        observer = io;
        return () => {
            io.disconnect();
            observer = undefined;
            near.clear();
        };
    });
    function watch(node: HTMLElement) {
        const io = observer;
        if (!io) return;
        io.observe(node);
        return () => io.unobserve(node);
    }

    const tracks = $derived(queue.tracks);
    const PAGE = 100;

    const filtering = $derived(!!needle || person !== null);
    const search = $derived({ ...(needle && { q: needle }), ...(person && { requester: person.id }) });

    // The live queue carries the first page, so without a search the pages pick up after it
    let pageCount = $derived.by(() => {
        void search;
        return filtering ? 1 : 0;
    });
    const pages = $derived(
        Array.from({ length: pageCount }, (_, i) => music.queuePage({ guild, offset: (filtering ? 0 : tracks.length) + i * PAGE, ...search })),
    );
    // Stops at the first page still loading, so rows never land out of order
    const landed = $derived.by(() => {
        const waiting = pages.findIndex((page) => !page.current);
        return waiting === -1 ? pages.length : waiting;
    });
    const loaded = $derived(pages.slice(0, landed).flatMap((page) => page.current!.entries));

    // No intro animation: it measured each row's height, a forced layout per row that doubled every page's cost.
    let quiet = false;
    let shownPages = 0;
    $effect.pre(() => {
        const count = landed;
        untrack(() => {
            quiet = count > shownPages;
            shownPages = count;
        });
    });
    const failed = $derived(pages.find((page) => !page.current && page.error));
    const fetching = $derived(!failed && pages.some((page) => !page.current));
    const matched = $derived(filtering ? (pages[0]?.current?.matched ?? 0) : queue.total);

    function combined(): QueueEntry[] {
        return filtering ? loaded : [...tracks.map((track, index) => ({ index, track })), ...loaded];
    }
    let entries = $derived<QueueEntry[]>(combined());
    const more = $derived(!fetching && !failed && entries.length < matched);
    const loadAt = $derived(more ? Math.max(0, entries.length - 20) : -1);
    function loadMore() {
        if (more) pageCount += 1;
    }

    // Every push can shift the loaded pages, so they're fetched again while the old rows stay up
    let seen: QueueState | undefined;
    $effect(() => {
        const next = queue;
        if (seen && seen !== next) untrack(() => pages.forEach((page) => void page.refresh()));
        seen = next;
    });

    // The drop already shows where rows land, so its reorder must not animate again (see `sortable`)
    let dropping = $state(false);
    async function reorder(from: number, to: number) {
        const moved = entries[from];
        if (!moved) return;
        const next = entries.map((entry) => entry.track);
        next.splice(from, 1);
        next.splice(to, 0, moved.track);
        dropping = true;
        flushSync(() => (entries = next.map((track, index) => ({ index, track }))));
        dropping = false;
        if (!(await control(music.moveTrack({ guild, index: from, identifier: moved.track.identifier, to })))) entries = combined();
    }

    // The same song can be queued twice, hence which copy it is
    function keysOf(list: QueueEntry[]) {
        const seen: Record<string, number> = {};
        return list.map(({ track }) => `${track.identifier}:${(seen[track.identifier] = (seen[track.identifier] ?? -1) + 1)}`);
    }
    const keys = $derived(keysOf(entries));
    const shown = $derived(entries.map((entry, i) => ({ ...entry, key: keys[i] })));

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

    // No move animation on top: it pins leaving rows in place while the others slide over them
    function row(node: HTMLElement, _: unknown, { direction }: { direction: "in" | "out" | "both" }) {
        if (quiet && direction === "in") return { duration: 0 };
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

    // One phone drawer for the whole list. The song stays set after closing, so the content holds while it slides away.
    let menu = $state<(QueueEntry & { key: string }) | null>(null);
    let menuOpen = $state(false);
    function openMenu(entry: QueueEntry & { key: string }) {
        menu = entry;
        menuOpen = true;
    }
    $effect(() => {
        const list = entries;
        untrack(() => {
            if (menuOpen && menu) menu = relocate(menu, list);
        });
    });
    function fromMenu(act: (entry: QueueEntry & { key: string }) => void) {
        if (!menu || !menuOpen) return;
        menuOpen = false;
        act(menu);
    }

    const action = "ripple flex size-8 items-center justify-center rounded-xl text-gray-300 transition-colors";
    const neutral = [action, "hover:bg-gray-700 hover:text-gray-50"];
</script>

<!-- A new search swaps the whole list in, rather than animating hundreds of rows out one by one -->
{#key `${order}:${needle}:${person?.id}`}
    <ol class="flex flex-col gap-1" in:fade={{ duration: 200 }} {@attach sortable({ onmove: reorder, disabled: () => filtering || !!lock })}>
        {#each shown as { track, index, key }, i (key)}
            {@const at = { guild, index, identifier: track.identifier }}
            {@const removeLock = locked(access, { own: track.requester?.id === access.me })}
            {@const pending = busy.has(`jump:${key}`) || busy.has(`remove:${key}`)}
            <li
                in:row
                out:row
                data-sortable-index={index}
                data-key={key}
                {@attach watch}
                {@attach i === loadAt && visible(loadMore)}
                class={[
                    "group relative flex items-center gap-2 rounded-2xl p-2 transition-colors [contain-intrinsic-size:auto_4rem] [content-visibility:auto] hover:bg-gray-800 has-focus-visible:bg-gray-800 data-dragging:z-10 data-dragging:bg-gray-700 data-dragging:shadow-xl data-dragging:shadow-black/50 data-dragging:[content-visibility:visible]",
                    pending && "bg-gray-800",
                ]}
            >
                {#if near.has(key) || pending}
                    <TrackRow
                        {track}
                        play={{
                            onplay: () => run(`jump:${key}`, () => control(music.jumpToTrack(at))),
                            lock,
                            busy: busy.has(`jump:${key}`),
                        }}
                    >
                        {#snippet trailing()}
                            {#if mobile.current}
                                <Tooltip content="More">
                                    <button type="button" class={neutral} {@attach ripple} onclick={() => openMenu({ index, track, key })}>
                                        <MaterialSymbolsMoreVertRounded class="size-5" />
                                    </button>
                                </Tooltip>
                            {:else}
                                <span class="relative flex h-8 shrink-0 items-center justify-end">
                                    <span
                                        class={[
                                            "pr-2 font-mono text-xs text-gray-400 transition-opacity duration-200 ease-out group-hover:opacity-0 group-has-focus-visible:opacity-0 pointer-coarse:hidden",
                                            pending && "opacity-0",
                                        ]}
                                    >
                                        {track.isStream ? "Live" : time(track.lengthMs)}
                                    </span>
                                    <span
                                        class={[
                                            "absolute -inset-y-2 right-0 flex items-center gap-1 bg-linear-to-r from-transparent via-gray-800 via-40% to-gray-800 pl-12 transition-opacity duration-200 ease-out group-hover:pointer-events-auto group-hover:opacity-100 group-has-focus-visible:pointer-events-auto group-has-focus-visible:opacity-100 group-data-dragging:via-gray-700 group-data-dragging:to-gray-700 pointer-coarse:pointer-events-auto pointer-coarse:static pointer-coarse:bg-none pointer-coarse:pl-0 pointer-coarse:opacity-100",
                                            pending ? "pointer-events-auto opacity-100" : "pointer-events-none opacity-0",
                                        ]}
                                    >
                                        <Tooltip content={lock ?? (queue.total < 2 ? "Needs two songs or more" : "Move")}>
                                            <button
                                                type="button"
                                                aria-label="Move"
                                                class={neutral}
                                                disabled={pending || !!lock || queue.total < 2}
                                                {@attach ripple}
                                                onclick={() => onmove({ index, track })}
                                            >
                                                <MaterialSymbolsLowPriorityRounded class="size-4" />
                                            </button>
                                        </Tooltip>
                                        {#if track.requester}
                                            {@const requester = track.requester}
                                            <Tooltip content={lock ?? `Remove every song ${requester.name} added`}>
                                                <button
                                                    type="button"
                                                    class={neutral}
                                                    disabled={pending || !!lock}
                                                    {@attach ripple}
                                                    onclick={() => onremoveperson(requester)}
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
                                                {@attach ripple}
                                                onclick={() => run(`remove:${key}`, () => control(music.removeTrack(at), { announce: true }))}
                                            >
                                                {#if busy.has(`remove:${key}`)}<SvgSpinners90RingWithBg
                                                        class="size-4 text-red-400"
                                                    />{:else}<MaterialSymbolsCloseRounded class="size-4" />{/if}
                                            </button>
                                        </Tooltip>
                                    </span>
                                </span>
                            {/if}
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
                {:else}
                    <TrackRow {track}>
                        {#snippet trailing()}
                            <span class="flex h-8 shrink-0 items-center pr-2 font-mono text-xs text-gray-400 pointer-coarse:hidden">
                                {track.isStream ? "Live" : time(track.lengthMs)}
                            </span>
                            {#if mobile.current}
                                <span aria-hidden="true" class="flex size-8 shrink-0 items-center justify-center text-gray-300">
                                    <MaterialSymbolsMoreVertRounded class="size-5" />
                                </span>
                            {/if}
                        {/snippet}
                    </TrackRow>
                    <span aria-hidden="true" class="flex h-12 w-8 shrink-0 items-center justify-center text-gray-400">
                        <MaterialSymbolsDragIndicator class="size-5" />
                    </span>
                {/if}
            </li>
        {/each}
    </ol>
{/key}
{#if more}
    <!-- Remounts once a page lands, so a jump straight to the end keeps loading -->
    <div aria-hidden="true" class="h-px" {@attach visible(loadMore)}></div>
{/if}
{#if fetching}
    <TrackSkeleton label="Loading more songs" count={2} end={["time", "menu", "handle"]} />
{:else if failed}
    <p class="flex items-center gap-2 px-2 text-sm text-gray-400">
        Couldn't load {filtering && !shown.length ? "the search" : "more songs"}.
        <Button variant="ghost" size="xs" onclick={() => failed.refresh()}>Try again</Button>
    </p>
{:else if filtering && !shown.length}
    <p class="px-2 text-sm text-gray-400">No songs in the queue match.</p>
{:else if !more && !filtering}
    {@render end?.()}
{/if}

{#snippet option(Icon: Component, text: string, reason: string | null, onclick: () => void, danger = false)}
    <button type="button" class={[sheetItem, danger && "text-red-400"]} disabled={!!reason} {@attach ripple} {onclick}>
        <Icon aria-hidden="true" class={["size-5 shrink-0", !danger && "text-gray-400"]} />
        <span class="flex min-w-0 flex-col">
            <span class="truncate">{text}</span>
            {#if reason}<span class="truncate text-xs font-normal text-gray-400">{reason}</span>{/if}
        </span>
    </button>
{/snippet}

<Drawer bind:open={menuOpen} title="Song options">
    {#if menu}
        {@const { track, index } = menu}
        {@const requester = track.requester}
        <div class="flex flex-col gap-4">
            <div class="flex items-center gap-4 rounded-2xl bg-gray-800 p-4">
                <Cover src={track.artworkUrl} class="size-14 rounded-xl" />
                <span class="flex min-w-0 flex-1 flex-col gap-1">
                    <span class="truncate font-semibold">{track.title}</span>
                    <span class="truncate text-xs text-gray-400">{track.author}</span>
                    <span class="flex min-w-0 items-center gap-2 text-xs text-gray-400">
                        <span class="shrink-0 font-mono">#{formatCount(index + 1)} · {track.isStream ? "Live" : time(track.lengthMs)}</span>
                        {#if requester}
                            <span aria-hidden="true">·</span>
                            <span class="flex min-w-0 items-center gap-1">
                                <Avatar src={requester.avatarUrl} name={requester.name} class="size-4 text-[0.5rem]" />
                                <span class="sr-only">Added by</span>
                                <span class="truncate">{requester.name}</span>
                            </span>
                        {/if}
                    </span>
                </span>
            </div>
            <div class="flex flex-col">
                {@render option(MaterialSymbolsPlayArrowRounded, "Play now", lock, () =>
                    fromMenu(({ index, track, key }) =>
                        run(`jump:${key}`, () => control(music.jumpToTrack({ guild, index, identifier: track.identifier }))),
                    ),
                )}
                {@render option(MaterialSymbolsLowPriorityRounded, "Move", lock ?? (queue.total < 2 ? "Needs two songs or more" : null), () =>
                    fromMenu(({ index, track }) => onmove({ index, track })),
                )}
                {#if requester}
                    {@render option(MaterialSymbolsPersonRemoveRounded, `Remove every song ${requester.name} added`, lock, () =>
                        fromMenu(() => onremoveperson(requester)),
                    )}
                {/if}
                {@render option(
                    MaterialSymbolsCloseRounded,
                    "Remove",
                    locked(access, { own: requester?.id === access.me }),
                    () =>
                        fromMenu(({ index, track, key }) =>
                            run(`remove:${key}`, () =>
                                control(music.removeTrack({ guild, index, identifier: track.identifier }), { announce: true }),
                            ),
                        ),
                    true,
                )}
            </div>
        </div>
    {/if}
</Drawer>
