<script module lang="ts">
    type Source = "youtube_music" | "youtube" | "spotify" | "apple_music";

    // The ones the Lavalink node answers for; SoundCloud and Deezer came back empty or with errors
    const SOURCES: Source[] = ["youtube_music", "youtube", "spotify", "apple_music"];
</script>

<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Cover from "#lib/components/ui/Cover.svelte";
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import OverlayScrollbar from "#lib/components/ui/OverlayScrollbar.svelte";
    import Segmented from "#lib/components/ui/Segmented.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { errorMessage } from "#lib/errors.ts";
    import { plural, time } from "#lib/format.ts";
    import { BRAND_LABELS, linkBrand, LOGOS } from "#lib/music/brands.ts";
    import * as music from "#lib/music/music.remote.ts";
    import type { SearchResults, Track } from "@square/api-client";
    import { SvelteSet } from "svelte/reactivity";
    import { scale } from "svelte/transition";
    import MaterialSymbolsAddRounded from "~icons/material-symbols/add-rounded";
    import MaterialSymbolsBlockRounded from "~icons/material-symbols/block-rounded";
    import MaterialSymbolsCloseRounded from "~icons/material-symbols/close-rounded";
    import MaterialSymbolsLinkRounded from "~icons/material-symbols/link-rounded";
    import MaterialSymbolsPlayArrowRounded from "~icons/material-symbols/play-arrow-rounded";
    import MaterialSymbolsSearchRounded from "~icons/material-symbols/search-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";
    import CoverPlay from "./CoverPlay.svelte";
    import { control } from "./player.ts";
    import TrackSkeleton from "./TrackSkeleton.svelte";

    let {
        guild,
        lock = null,
        playLock = null,
        sheet = false,
        class: className,
    }: { guild: string; lock?: string | null; playLock?: string | null; sheet?: boolean; class?: string } = $props();

    const DEBOUNCE_MS = 450;
    const id = $props.id();

    let text = $state("");
    let source = $state<Source>("youtube_music");
    let results = $state.raw<SearchResults | null>(null);
    let searching = $state(false);
    let problem = $state("");
    const adding = new SvelteSet<string>();
    let latest = 0;
    let list = $state<HTMLElement | null>(null);
    let input = $state<HTMLInputElement | null>(null);
    let root = $state<HTMLElement | null>(null);
    let open = $state(false);
    let active = $state(-1);

    const link = $derived(linkBrand(text));
    const shown = $derived(sheet || open);

    async function search() {
        const query = text.trim();
        const ticket = ++latest;
        if (!query) return;
        searching = true;
        try {
            const found = await music.searchMusic({ guild, query, source });
            // A slower, older search must not overwrite the one the member is looking at
            if (ticket === latest) {
                results = found;
                problem = "";
                active = -1;
            }
        } catch (err) {
            if (ticket === latest) problem = errorMessage(err, "Search isn't available right now.");
        } finally {
            if (ticket === latest) searching = false;
        }
    }

    let timer: ReturnType<typeof setTimeout> | undefined;

    // Emptying the box drops the old results right away, and any search still on its way
    $effect(() => {
        if (text.trim()) return;
        clearTimeout(timer);
        latest++;
        results = null;
        problem = "";
        searching = false;
        active = -1;
    });
    $effect(() => () => clearTimeout(timer));
    function schedule() {
        open = true;
        clearTimeout(timer);
        timer = setTimeout(search, DEBOUNCE_MS);
    }

    function pick(next: Source) {
        source = next;
        if (text.trim()) void search();
    }

    type Option = { key: string; query: string; track?: Track };
    const options = $derived.by<Option[]>(() => {
        if (!results) return [];
        const all: Option[] = results.playlist ? [{ key: "playlist", query: text.trim() }] : [];
        for (const [i, track] of results.tracks.entries()) if (track.uri) all.push({ key: `${i}:${track.identifier}`, query: track.uri, track });
        return all;
    });
    const optionId = (key: string) => `${id}-${key.replace(/[^\w-]/g, "_")}`;

    async function add(option: Option) {
        if (lock || adding.has(option.key)) return;
        adding.add(option.key);
        await control(music.playQuery({ guild, query: option.query }), { announce: true });
        adding.delete(option.key);
    }

    const playKey = (option: Option) => `play:${option.key}`;
    async function play(option: Option) {
        if (playLock || adding.has(playKey(option))) return;
        adding.add(playKey(option));
        await control(music.playQuery({ guild, query: option.query, now: true }), { announce: true });
        adding.delete(playKey(option));
    }

    function move(by: number) {
        if (!options.length) return;
        active = (active + by + options.length) % options.length;
        document.getElementById(optionId(options[active].key))?.scrollIntoView({ block: "nearest" });
    }

    function onkeydown(event: KeyboardEvent) {
        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            open = true;
            move(event.key === "ArrowDown" ? 1 : -1);
        } else if (event.key === "Enter") {
            event.preventDefault();
            if (active >= 0 && options[active]) void (event.shiftKey ? play(options[active]) : add(options[active]));
            else {
                clearTimeout(timer);
                void search();
            }
        } else if (event.key === "Escape" && open && !sheet) {
            event.preventDefault();
            open = false;
        }
    }

    $effect(() => {
        if (sheet) return;
        const onKey = (event: KeyboardEvent) => {
            const target = event.target as HTMLElement | null;
            // Escape from a result's own button, which the input's handler never hears
            if (event.key === "Escape" && open && target !== input && target && root?.contains(target)) {
                open = false;
                target.blur();
                return;
            }
            if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey) return;
            if (target?.closest("input, textarea, select, [contenteditable='true']")) return;
            event.preventDefault();
            input?.focus();
        };
        addEventListener("keydown", onKey);
        return () => removeEventListener("keydown", onKey);
    });

    function onfocusout(event: FocusEvent) {
        if (!root?.contains(event.relatedTarget as Node | null)) open = false;
    }
</script>

{#snippet sources()}
    {#if link}
        {@const Logo = link === "link" ? MaterialSymbolsLinkRounded : LOGOS[link]}
        <div class="flex h-10 shrink-0 items-center gap-2 rounded-2xl bg-white/5 px-3 text-sm">
            <Logo aria-hidden="true" class="size-4 shrink-0" />
            <span class="font-semibold">{link === "link" ? "Link" : `${BRAND_LABELS[link]} link`}</span>
            <span class="truncate text-gray-400">· source picked from the link</span>
        </div>
    {:else}
        <Segmented
            label="Search on"
            options={SOURCES.map((value) => ({ value, label: BRAND_LABELS[value], icon: LOGOS[value] }))}
            bind:value={() => source, pick}
            class="shrink-0 bg-gray-900"
        />
    {/if}
{/snippet}

{#snippet status(option: Option, idle: string)}
    {@const queuing = adding.has(option.key)}
    <span class="font-mono text-xs text-gray-400 group-hover:hidden group-aria-selected:hidden pointer-coarse:hidden" class:hidden={queuing}>
        {idle}
    </span>
    <Tooltip content={lock ?? "Add to the queue"}>
        <button
            type="button"
            tabindex="-1"
            aria-busy={queuing}
            disabled={!!lock || queuing}
            class={[
                "size-8 items-center justify-center rounded-xl bg-white/10 text-gray-100 transition-colors group-hover:flex group-aria-selected:flex hover:bg-white/20 disabled:opacity-40 pointer-coarse:flex",
                queuing ? "flex" : "hidden",
            ]}
            onclick={() => add(option)}
        >
            {#if queuing}<SvgSpinners90RingWithBg class="size-4" />{:else}<MaterialSymbolsAddRounded class="size-5" />{/if}
        </button>
    </Tooltip>
{/snippet}

{#snippet actions(option: Option, addLabel: string)}
    {@const playing = adding.has(playKey(option))}
    {@const queuing = adding.has(option.key)}
    <span class="flex shrink-0 items-center gap-2">
        <Tooltip content={playLock}>
            <button
                type="button"
                tabindex="-1"
                disabled={!!playLock || playing}
                class="ripple flex h-10 items-center gap-2 rounded-2xl bg-accent px-4 text-sm font-semibold text-cyan-950 transition-colors hover:bg-cyan-300 disabled:opacity-50 [&_svg]:size-5"
                {@attach ripple}
                onclick={() => play(option)}
            >
                {#if playing}<SvgSpinners90RingWithBg class="size-4!" />{:else}<MaterialSymbolsPlayArrowRounded />{/if}Play
            </button>
        </Tooltip>
        <Tooltip content={lock ?? "Add to the queue"}>
            <button
                type="button"
                tabindex="-1"
                disabled={!!lock || queuing}
                class={[
                    "ripple flex h-10 items-center justify-center gap-2 rounded-2xl bg-white/10 text-sm font-semibold transition-colors hover:bg-white/15 disabled:opacity-50 [&_svg]:size-5",
                    addLabel ? "px-4" : "w-10",
                ]}
                {@attach ripple}
                onclick={() => add(option)}
            >
                {#if queuing}<SvgSpinners90RingWithBg class="size-4!" />{:else if !addLabel}<MaterialSymbolsAddRounded />{/if}{addLabel}
            </button>
        </Tooltip>
    </span>
{/snippet}

{#snippet body()}
    {#if lock && results?.tracks.length}
        <p class="mb-2 flex items-center gap-2 rounded-2xl bg-amber-400/10 px-3 py-2 text-sm text-amber-300">
            <MaterialSymbolsBlockRounded class="size-4 shrink-0" />{lock}
        </p>
    {/if}
    {#if searching && !results}
        <TrackSkeleton label="Searching" />
    {:else if problem}
        <EmptyState tone="danger" compact title="Couldn't search" text={problem} retry={search} />
    {:else if results}
        <!-- The ARIA combobox pattern: focus stays in the box, which owns the keys, so options take clicks only and pressing one must not blur it -->
        <ul
            id="{id}-list"
            role="listbox"
            aria-label="Search results"
            class={["flex flex-col gap-1 transition-opacity", searching && "opacity-50"]}
            onmousedown={(event) => event.preventDefault()}
        >
            {#each options as option, i (option.key)}
                {@const selected = i === active}
                {@const busy = adding.has(option.key)}
                {#if !option.track && results.playlist}
                    <li
                        id={optionId(option.key)}
                        role="option"
                        aria-selected={selected}
                        aria-disabled={!!lock}
                        aria-busy={busy}
                        class={[
                            "group flex items-center gap-4 rounded-2xl bg-white/5 p-2 pr-3 transition-colors hover:bg-white/10 aria-selected:bg-white/10",
                            lock && "opacity-50",
                        ]}
                        onmouseenter={() => (active = i)}
                    >
                        <Cover src={results.playlist.artworkUrl} class="size-14 rounded-2xl" />
                        <span class="flex min-w-0 flex-1 flex-col">
                            <span class="truncate font-semibold">{results.playlist.name}</span>
                            <span class="text-xs text-gray-400">
                                Playlist · {plural(results.playlist.trackCount, "song")}{results.tracks.length < results.playlist.trackCount
                                    ? `, first ${results.tracks.length} below`
                                    : ""}
                            </span>
                        </span>
                        {@render actions(option, "Add all")}
                    </li>
                {:else if option.track && i === 0 && !results.playlist}
                    {@const track = option.track}
                    <li
                        id={optionId(option.key)}
                        role="option"
                        aria-selected={selected}
                        aria-disabled={!!lock}
                        aria-busy={busy}
                        aria-label="{track.title} by {track.author}, top result"
                        class={[
                            "group mb-1 flex items-center gap-4 rounded-2xl bg-white/5 p-3 transition-colors hover:bg-white/10 aria-selected:bg-white/10",
                            lock && "opacity-50",
                        ]}
                        onmouseenter={() => (active = i)}
                    >
                        <Cover src={track.artworkUrl} lazy class="size-16 rounded-2xl md:size-18" />
                        <span class="flex min-w-0 flex-1 flex-col gap-0.5">
                            <span class="text-xs text-gray-400">Top result</span>
                            <span class="truncate font-display text-lg font-semibold md:text-xl">{track.title}</span>
                            <span class="truncate text-sm text-gray-400">
                                {track.author} · <span class="font-mono text-xs">{track.isStream ? "Live" : time(track.lengthMs)}</span>
                            </span>
                        </span>
                        {@render actions(option, "")}
                    </li>
                {:else if option.track}
                    {@const track = option.track}
                    <li
                        id={optionId(option.key)}
                        role="option"
                        aria-selected={selected}
                        aria-disabled={!!lock}
                        aria-busy={busy}
                        aria-label="{track.title} by {track.author}"
                        class={[
                            "group flex h-14 items-center gap-3 rounded-2xl px-2 transition-colors hover:bg-white/10 aria-selected:bg-white/10",
                            lock && "opacity-50",
                        ]}
                        onmouseenter={() => (active = i)}
                    >
                        {#if results.playlist}
                            <span class="w-6 shrink-0 text-center font-mono text-xs text-gray-400">{i}</span>
                        {/if}
                        <CoverPlay
                            src={track.artworkUrl}
                            size="size-10"
                            radius="rounded-xl"
                            label={track.title}
                            lock={playLock}
                            busy={adding.has(playKey(option))}
                            focusable={false}
                            onplay={() => play(option)}
                        />
                        <span class="flex min-w-0 flex-1 flex-col">
                            <span class="truncate text-sm font-medium">{track.title}</span>
                            <span class="truncate text-xs text-gray-400">{track.author}</span>
                        </span>
                        <span class="flex w-12 shrink-0 justify-end">
                            {@render status(option, track.isStream ? "Live" : time(track.lengthMs))}
                        </span>
                    </li>
                {/if}
            {:else}
                <li class="px-2 py-4 text-sm text-gray-400">No results. Try other words, or another source.</li>
            {/each}
        </ul>
    {:else}
        <p class="px-2 py-4 text-sm text-gray-400">Search for a song, or paste a link from any supported source.</p>
    {/if}
{/snippet}

<div
    bind:this={root}
    role="search"
    class={["relative", sheet && "flex min-h-0 flex-1 flex-col gap-4", className]}
    onfocusin={() => (open = true)}
    {onfocusout}
>
    <label
        class={[
            "flex items-center gap-2 transition-[background-color,box-shadow]",
            sheet
                ? "mx-4 h-12 shrink-0 rounded-control-lg bg-gray-800 px-4 focus-within:ring-2 focus-within:ring-accent/60"
                : "h-10 rounded-2xl px-3 backdrop-blur-xl",
            !sheet && (open ? "bg-gray-800 ring-2 ring-accent/60" : "bg-gray-800/70 hover:bg-gray-800"),
        ]}
    >
        <MaterialSymbolsSearchRounded aria-hidden="true" class="size-5 shrink-0 text-gray-400" />
        <input
            bind:this={input}
            bind:value={text}
            type="text"
            role="combobox"
            aria-label="Search music"
            aria-expanded={shown && !!results}
            aria-controls="{id}-list"
            aria-autocomplete="list"
            aria-activedescendant={active >= 0 && options[active] ? optionId(options[active].key) : undefined}
            autocomplete="off"
            spellcheck="false"
            placeholder="Search songs or paste a link"
            class="min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-gray-400 md:text-sm"
            oninput={schedule}
            {onkeydown}
        />
        {#if text}
            <button
                type="button"
                aria-label="Clear the search"
                class="flex size-6 shrink-0 items-center justify-center rounded-lg text-gray-400 transition-colors hover:bg-white/10 hover:text-gray-100"
                onclick={() => {
                    text = "";
                    input?.focus();
                }}
            >
                <MaterialSymbolsCloseRounded class="size-4" />
            </button>
        {/if}
        {#if !sheet}
            {@const Logo = link && link !== "link" ? LOGOS[link] : link ? MaterialSymbolsLinkRounded : LOGOS[source]}
            <span class="flex h-7 shrink-0 items-center gap-1.5 rounded-xl bg-white/10 px-2 text-xs font-medium">
                <Logo aria-hidden="true" class="size-4" /><span class="max-lg:sr-only">
                    {link ? (link === "link" ? "Link" : BRAND_LABELS[link]) : BRAND_LABELS[source]}
                </span>
            </span>
            {#if !open}<kbd
                    aria-hidden="true"
                    class="flex size-6 shrink-0 items-center justify-center rounded-lg bg-white/10 font-mono text-xs text-gray-400 max-lg:hidden"
                >
                    /
                </kbd>{/if}
        {/if}
    </label>

    {#if sheet}
        <div class="mx-4">{@render sources()}</div>
        <div class="relative min-h-0 flex-1">
            <div bind:this={list} aria-live="polite" class="size-full overflow-y-auto overscroll-contain px-2 pb-6">{@render body()}</div>
            <OverlayScrollbar viewport={list} inset={16} />
        </div>
    {:else if open}
        <div
            transition:scale={{ start: 0.97, duration: 150 }}
            class="absolute inset-x-0 top-full z-40 mt-2 flex max-h-[min(40rem,calc(100dvh-7rem))] origin-top flex-col gap-3 rounded-3xl bg-gray-800 p-2 shadow-2xl shadow-black/60"
        >
            {@render sources()}
            <div class="relative flex min-h-0 flex-col">
                <div bind:this={list} aria-live="polite" class="min-h-0 overflow-y-auto overscroll-contain">{@render body()}</div>
                <OverlayScrollbar viewport={list} inset={8} />
            </div>
            <div aria-hidden="true" class="flex gap-4 px-2 pb-1 font-mono text-2xs text-gray-500">
                <span>↑↓ move</span><span>Enter add</span><span>Shift Enter play</span><span class="ml-auto">Esc close</span>
            </div>
        </div>
    {/if}
</div>
