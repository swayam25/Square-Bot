<script module lang="ts">
    type Source = "youtube_music" | "youtube" | "spotify" | "apple_music";

    // The ones the Lavalink node answers for; SoundCloud and Deezer came back empty or with errors
    const SOURCES: Source[] = ["youtube_music", "youtube", "spotify", "apple_music"];
</script>

<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Cover from "#lib/components/ui/Cover.svelte";
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import FilterChip from "#lib/components/ui/FilterChip.svelte";
    import OverlayScrollbar from "#lib/components/ui/OverlayScrollbar.svelte";
    import ScrollRow from "#lib/components/ui/ScrollRow.svelte";
    import Segmented from "#lib/components/ui/Segmented.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { errorMessage } from "#lib/errors.ts";
    import { plural, time } from "#lib/format.ts";
    import { BRAND_LABELS, linkBrand, LOGOS } from "#lib/music/brands.ts";
    import { SEARCH_KINDS, type SearchKind } from "#lib/music/catalog.ts";
    import * as music from "#lib/music/music.remote.ts";
    import type { CatalogSearch, SearchResults, Track } from "@square/api-client";
    import { SvelteSet } from "svelte/reactivity";
    import { scale } from "svelte/transition";
    import MaterialSymbolsAddRounded from "~icons/material-symbols/add-rounded";
    import MaterialSymbolsBlockRounded from "~icons/material-symbols/block-rounded";
    import MaterialSymbolsChevronRightRounded from "~icons/material-symbols/chevron-right-rounded";
    import MaterialSymbolsCloseRounded from "~icons/material-symbols/close-rounded";
    import MaterialSymbolsLinkRounded from "~icons/material-symbols/link-rounded";
    import MaterialSymbolsPlayArrowRounded from "~icons/material-symbols/play-arrow-rounded";
    import MaterialSymbolsSearchRounded from "~icons/material-symbols/search-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";
    import { albumLine, albumPage, artistPage, playlistPage, type BrowsePage } from "./browse.svelte.ts";
    import CatalogCard from "./CatalogCard.svelte";
    import CoverPlay from "./CoverPlay.svelte";
    import { control } from "./player.ts";
    import TrackSkeleton from "./TrackSkeleton.svelte";

    let {
        guild,
        lock = null,
        playLock = null,
        sheet = false,
        onopen,
        class: className,
    }: {
        guild: string;
        lock?: string | null;
        playLock?: string | null;
        sheet?: boolean;
        onopen: (page: BrowsePage) => void;
        class?: string;
    } = $props();

    const DEBOUNCE_MS = 450;
    const id = $props.id();

    let text = $state("");
    let source = $state<Source>("youtube_music");
    let kind = $state<SearchKind>("all");
    // YouTube Music searches its own catalog, which knows artists, albums and playlists; the rest ask the Lavalink node
    let results = $state.raw<{ from: "node"; found: SearchResults } | { from: "catalog"; found: CatalogSearch; kind: SearchKind } | null>(null);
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
    const catalog = $derived(source === "youtube_music" && !link);
    const KIND_LABELS: Record<SearchKind, string> = {
        all: "All",
        songs: "Songs",
        videos: "Videos",
        albums: "Albums",
        artists: "Artists",
        playlists: "Playlists",
    };

    async function search() {
        const query = text.trim();
        const ticket = ++latest;
        if (!query) return;
        searching = true;
        try {
            const next: typeof results =
                source === "youtube_music" && !linkBrand(query)
                    ? { from: "catalog", found: await music.catalogSearch({ guild, q: query, type: kind }), kind }
                    : { from: "node", found: await music.searchMusic({ guild, query, source }) };
            // A slower, older search must not overwrite the one the member is looking at
            if (ticket === latest) {
                results = next;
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

    function filter(next: SearchKind) {
        kind = next;
        if (text.trim()) void search();
    }

    type Option =
        | { key: string; kind: "list"; query: string }
        | { key: string; kind: "song"; query: string; track: Track; top: boolean }
        | { key: string; kind: "page"; page: BrowsePage; line: string; round: boolean; query: string | null; top: boolean };
    type Section = { title: string | null; options: Option[]; strip?: boolean };

    const ALL_LIMITS = { songs: 4, artists: 3, albums: 3, playlists: 3, videos: 3 };

    const sections = $derived.by<Section[]>(() => {
        if (!results) return [];
        if (results.from === "node") {
            const { found } = results;
            const all: Option[] = found.playlist ? [{ key: "playlist", kind: "list", query: text.trim() }] : [];
            for (const [i, track] of found.tracks.entries()) {
                if (track.uri) all.push({ key: `${i}:${track.identifier}`, kind: "song", query: track.uri, track, top: i === 0 && !found.playlist });
            }
            return [{ title: null, options: all }];
        }
        const { found } = results;
        const filtered = results.kind !== "all";
        const song = (section: string, track: Track, top = false): Option[] =>
            track.uri ? [{ key: `${section}:${track.identifier}`, kind: "song", query: track.uri, track, top }] : [];
        const artist = (section: string, item: CatalogSearch["artists"][number], top = false, strip = false): Option => ({
            key: `${section}:${item.id}`,
            kind: "page",
            page: artistPage(item),
            line: item.subscribers ? `${strip ? "" : "Artist · "}${item.subscribers} subscribers` : "Artist",
            round: true,
            query: null,
            top,
        });
        const album = (section: string, item: CatalogSearch["albums"][number], top = false): Option => ({
            key: `${section}:${item.id}`,
            kind: "page",
            page: albumPage(item),
            line: albumLine(item),
            round: false,
            query: item.playUrl,
            top,
        });
        const playlist = (section: string, item: CatalogSearch["playlists"][number], top = false): Option => ({
            key: `${section}:${item.id}`,
            kind: "page",
            page: playlistPage(item),
            line: ["Playlist", item.author, item.trackCount ? plural(item.trackCount, "song") : null].filter(Boolean).join(" · "),
            round: false,
            query: item.playUrl,
            top,
        });
        const limit = <T,>(list: T[], name: keyof typeof ALL_LIMITS) => (filtered ? list : list.slice(0, ALL_LIMITS[name]));
        const top = found.top;
        const groups: Section[] = [];
        if (top) {
            const best = top.song
                ? song("top", top.song, true)
                : top.artist
                  ? [artist("top", top.artist, true)]
                  : top.album
                    ? [album("top", top.album, true)]
                    : top.playlist
                      ? [playlist("top", top.playlist, true)]
                      : [];
            groups.push({ title: "Top result", options: best });
        }
        const songs = found.songs.filter((item) => item.identifier !== top?.song?.identifier);
        groups.push({ title: "Songs", options: limit(songs, "songs").flatMap((item) => song("songs", item)) });
        groups.push({
            title: "Artists",
            options: limit(
                found.artists.filter((item) => item.id !== top?.artist?.id),
                "artists",
            ).map((item) => artist("artists", item, false, !filtered)),
            strip: !filtered,
        });
        groups.push({
            title: "Albums",
            options: limit(
                found.albums.filter((item) => item.id !== top?.album?.id),
                "albums",
            ).map((item) => album("albums", item)),
        });
        groups.push({
            title: "Playlists",
            options: limit(
                found.playlists.filter((item) => item.id !== top?.playlist?.id),
                "playlists",
            ).map((item) => playlist("playlists", item)),
        });
        groups.push({ title: "Videos", options: limit(found.videos, "videos").flatMap((item) => song("videos", item)) });
        const kept = groups.filter((group) => group.options.length);
        return filtered ? kept.map((group) => ({ ...group, title: null })) : kept;
    });
    const options = $derived(sections.flatMap((section) => section.options));
    const indexOf = $derived(new Map(options.map((option, i) => [option.key, i])));
    const optionId = (key: string) => `${id}-${key.replace(/[^\w-]/g, "_")}`;

    async function add(option: Option) {
        if (!option.query || lock || adding.has(option.key)) return;
        adding.add(option.key);
        await control(music.playQuery({ guild, query: option.query }), { announce: true });
        adding.delete(option.key);
    }

    const playKey = (option: Option) => `play:${option.key}`;
    async function play(option: Option) {
        if (!option.query || playLock || adding.has(playKey(option))) return;
        adding.add(playKey(option));
        await control(music.playQuery({ guild, query: option.query, now: true }), { announce: true });
        adding.delete(playKey(option));
    }

    function choose(option: Option, event?: MouseEvent) {
        if (option.kind !== "page" || (event?.target as Element | null)?.closest("button")) return;
        open = false;
        input?.blur();
        onopen(option.page);
    }

    function move(by: number) {
        if (!options.length) return;
        active = (active + by + options.length) % options.length;
        document.getElementById(optionId(options[active].key))?.scrollIntoView({ block: "nearest", inline: "nearest" });
    }

    function onkeydown(event: KeyboardEvent) {
        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            open = true;
            move(event.key === "ArrowDown" ? 1 : -1);
        } else if (event.key === "Enter") {
            event.preventDefault();
            const option = options[active];
            if (option?.kind === "page" && !event.shiftKey) choose(option);
            else if (option) void (event.shiftKey ? play(option) : add(option));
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
        {#if catalog}
            <ScrollRow role="radiogroup" aria-label="Show" class="shrink-0 gap-2">
                {#each SEARCH_KINDS as value (value)}
                    <FilterChip checked={kind === value} onclick={() => filter(value)}>{KIND_LABELS[value]}</FilterChip>
                {/each}
            </ScrollRow>
        {/if}
    {/if}
{/snippet}

{#snippet status(option: Option, idle: string)}
    {@const queuing = adding.has(option.key)}
    <span class="font-mono text-xs text-gray-400 group-hover:hidden group-aria-selected:hidden pointer-coarse:hidden" class:hidden={queuing}>
        {idle}
    </span>
    <Tooltip content={lock ?? (option.kind === "page" ? "Add all to the queue" : "Add to the queue")}>
        <button
            type="button"
            tabindex="-1"
            aria-label={option.kind === "page" ? `Add all of ${option.page.title} to the queue` : "Add to the queue"}
            aria-busy={queuing}
            disabled={!!lock || queuing}
            class={[
                "ripple size-8 items-center justify-center rounded-xl bg-white/10 text-gray-100 transition-colors group-hover:flex group-aria-selected:flex hover:bg-white/20 disabled:opacity-40 pointer-coarse:flex",
                queuing ? "flex" : "hidden",
            ]}
            {@attach ripple}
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
    {#if lock && options.some((option) => option.kind !== "page")}
        <p class="mb-2 flex items-center gap-2 rounded-2xl bg-amber-400/10 px-3 py-2 text-sm text-amber-300">
            <MaterialSymbolsBlockRounded class="size-4 shrink-0" />{lock}
        </p>
    {/if}
    {#if searching && !results}
        <div aria-hidden="true" class="mb-1 flex items-center gap-4 rounded-2xl bg-white/5 p-3">
            <span class="size-16 shrink-0 skeleton rounded-2xl md:size-18"></span>
            <span class="flex flex-1 flex-col gap-2">
                <span class="h-3 w-16 skeleton rounded-md"></span>
                <span class="h-5 w-3/5 skeleton rounded-md"></span>
                <span class="h-3 w-2/5 skeleton rounded-md"></span>
            </span>
        </div>
        <TrackSkeleton label="Searching" count={5} compact />
    {:else if problem}
        <!-- Focus goes back to the box first: the retry swaps this button out, and losing focus with it would close the panel -->
        <EmptyState
            tone="danger"
            compact
            title="Couldn't search"
            text={problem}
            retry={() => {
                input?.focus();
                return search();
            }}
        />
    {:else if results}
        {@const list = results.from === "node" ? results.found : null}
        <!-- The ARIA combobox pattern: focus stays in the box, which owns the keys, so options take clicks only and pressing one must not blur it -->
        <div
            id="{id}-list"
            role="listbox"
            aria-label="Search results"
            tabindex="-1"
            class={["flex flex-col gap-3 transition-opacity", searching && "opacity-50"]}
            onmousedown={(event) => event.preventDefault()}
        >
            {#each sections as section, s (section.title ?? s)}
                {#if section.strip}
                    <div class="flex flex-col gap-1">
                        <p id="{id}-group-{s}" class="px-2 pb-1 text-xs font-semibold text-gray-400">{section.title}</p>
                        <ScrollRow as="ul" role="group" aria-labelledby="{id}-group-{s}" class="gap-3 px-2">
                            {#each section.options as option (option.key)}
                                {#if option.kind === "page"}
                                    {@const i = indexOf.get(option.key) ?? -1}
                                    <CatalogCard
                                        title={option.page.title}
                                        subtitle={option.line}
                                        artworkUrl={option.page.artworkUrl}
                                        round
                                        small
                                        onopen={() => choose(option)}
                                        option={{ id: optionId(option.key), selected: i === active, onhover: () => (active = i) }}
                                    />
                                {/if}
                            {/each}
                        </ScrollRow>
                    </div>
                {:else}
                    <ul
                        role="group"
                        aria-labelledby={section.title ? `${id}-group-${s}` : undefined}
                        aria-label={section.title ? undefined : "Results"}
                        class="flex flex-col gap-1"
                    >
                        {#if section.title}
                            <li role="presentation" id="{id}-group-{s}" class="px-2 pb-1 text-xs font-semibold text-gray-400">{section.title}</li>
                        {/if}
                        {#each section.options as option (option.key)}
                            {@const i = indexOf.get(option.key) ?? -1}
                            {@const selected = i === active}
                            {@const busy = adding.has(option.key)}
                            {#if option.kind === "list" && list?.playlist}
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
                                    <Cover src={list.playlist.artworkUrl} class="size-14 rounded-2xl" />
                                    <span class="flex min-w-0 flex-1 flex-col">
                                        <span class="truncate font-semibold">{list.playlist.name}</span>
                                        <span class="text-xs text-gray-400">
                                            Playlist · {plural(list.playlist.trackCount, "song")}{list.tracks.length < list.playlist.trackCount
                                                ? `, first ${list.tracks.length} below`
                                                : ""}
                                        </span>
                                    </span>
                                    {@render actions(option, "Add all")}
                                </li>
                            {:else if option.kind === "song" && option.top}
                                {@const track = option.track}
                                <li
                                    id={optionId(option.key)}
                                    role="option"
                                    aria-selected={selected}
                                    aria-disabled={!!lock}
                                    aria-busy={busy}
                                    aria-label="{track.title} by {track.author}, top result"
                                    class={[
                                        "group flex items-center gap-4 rounded-2xl bg-white/5 p-3 transition-colors hover:bg-white/10 aria-selected:bg-white/10",
                                        lock && "opacity-50",
                                    ]}
                                    onmouseenter={() => (active = i)}
                                >
                                    <Cover src={track.artworkUrl} lazy class="size-16 rounded-2xl md:size-18" />
                                    <span class="flex min-w-0 flex-1 flex-col gap-0.5">
                                        {#if !section.title}<span class="text-xs text-gray-400">Top result</span>{/if}
                                        <span class="truncate font-display text-lg font-semibold md:text-xl">{track.title}</span>
                                        <span class="truncate text-sm text-gray-400">
                                            {track.author}{#if track.isStream || track.lengthMs}
                                                · <span class="font-mono text-xs">{track.isStream ? "Live" : time(track.lengthMs)}</span>{/if}
                                        </span>
                                    </span>
                                    {@render actions(option, "")}
                                </li>
                            {:else if option.kind === "song"}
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
                                    {#if list?.playlist}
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
                                        {@render status(option, track.isStream ? "Live" : track.lengthMs ? time(track.lengthMs) : "")}
                                    </span>
                                </li>
                            {:else if option.kind === "page"}
                                {@const radius = option.round ? "rounded-icon" : option.top ? "rounded-2xl" : "rounded-xl"}
                                <!-- The box owns the keys here too: Enter on the active option opens it -->
                                <!-- svelte-ignore a11y_click_events_have_key_events -->
                                <li
                                    id={optionId(option.key)}
                                    role="option"
                                    aria-selected={selected}
                                    aria-label="{option.page.title}, {option.line}"
                                    class={[
                                        "group flex cursor-pointer items-center rounded-2xl transition-colors hover:bg-white/10 aria-selected:bg-white/10",
                                        option.top ? "gap-4 bg-white/5 p-3" : "h-14 gap-3 px-2",
                                    ]}
                                    onmouseenter={() => (active = i)}
                                    onclick={(event) => choose(option, event)}
                                >
                                    {#if option.query}
                                        <CoverPlay
                                            src={option.page.artworkUrl}
                                            size={option.top ? "size-16 md:size-18" : "size-10"}
                                            {radius}
                                            label={option.page.title}
                                            lock={playLock}
                                            busy={adding.has(playKey(option))}
                                            focusable={false}
                                            onplay={() => play(option)}
                                        />
                                    {:else}
                                        <Cover src={option.page.artworkUrl} lazy class={[option.top ? "size-16 md:size-18" : "size-10", radius]} />
                                    {/if}
                                    <span class={["flex min-w-0 flex-1 flex-col", option.top && "gap-0.5"]}>
                                        <span
                                            class={["truncate", option.top ? "font-display text-lg font-semibold md:text-xl" : "text-sm font-medium"]}
                                        >
                                            {option.page.title}
                                        </span>
                                        <span class={["truncate text-gray-400", option.top ? "text-sm" : "text-xs"]}>{option.line}</span>
                                    </span>
                                    {#if option.query}
                                        <span class="flex shrink-0 justify-end">{@render status(option, "")}</span>
                                    {/if}
                                    <MaterialSymbolsChevronRightRounded aria-hidden="true" class="size-5 shrink-0 text-gray-400" />
                                </li>
                            {/if}
                        {/each}
                    </ul>
                {/if}
            {:else}
                <p class="px-2 py-4 text-sm text-gray-400">No results. Try other words, or another source.</p>
            {/each}
        </div>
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
            placeholder={catalog ? "Search songs, artists, albums or paste a link" : "Search songs or paste a link"}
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
                <span>↑↓ move</span><span>Enter add or open</span><span>Shift Enter play</span><span class="ml-auto">Esc close</span>
            </div>
        </div>
    {/if}
</div>
