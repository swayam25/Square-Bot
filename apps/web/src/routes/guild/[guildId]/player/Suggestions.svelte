<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Cover from "#lib/components/ui/Cover.svelte";
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import ScrollRow from "#lib/components/ui/ScrollRow.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { time } from "#lib/format.ts";
    import * as music from "#lib/music/music.remote.ts";
    import type { Track } from "@square/api-client";
    import type { Component } from "svelte";
    import { SvelteSet } from "svelte/reactivity";
    import MaterialSymbolsAddRounded from "~icons/material-symbols/add-rounded";
    import MaterialSymbolsArtistRounded from "~icons/material-symbols/artist-rounded";
    import MaterialSymbolsAutoAwesomeRounded from "~icons/material-symbols/auto-awesome-rounded";
    import MaterialSymbolsPlayArrowRounded from "~icons/material-symbols/play-arrow-rounded";
    import MaterialSymbolsRadioRounded from "~icons/material-symbols/radio-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";
    import CoverPlay from "./CoverPlay.svelte";
    import { control, type Access } from "./player.ts";
    import TrackRow from "./TrackRow.svelte";
    import TrackSkeleton from "./TrackSkeleton.svelte";

    let { guild, track, access, cutLock }: { guild: string; track: Track; access: Access; cutLock: string | null } = $props();

    const suggestionsQuery = $derived(music.musicSuggestions({ guild, track: track.identifier }));
    const found = $derived(suggestionsQuery.current);
    const top = $derived(found?.similar[0]);
    const similar = $derived(found?.similar.slice(1) ?? []);

    const busy = new SvelteSet<string>();
    async function send(song: Track, now: boolean) {
        const key = `${now ? "play" : "add"}:${song.identifier}`;
        if (!song.uri || busy.has(key)) return;
        busy.add(key);
        const ok = await control(music.playQuery({ guild, query: song.uri, now }), { announce: true });
        busy.delete(key);
        if (ok && !now) void suggestionsQuery.refresh();
    }
    const adding = (song: Track) => busy.has(`add:${song.identifier}`);
    const playing = (song: Track) => busy.has(`play:${song.identifier}`);
</script>

{#snippet shelf(Icon: Component, title: string, meta: string)}
    <div class="flex min-h-8 items-center gap-2 px-2">
        <Icon aria-hidden="true" class="size-4 shrink-0 text-gray-400" />
        <h4 class="min-w-0 truncate text-sm font-semibold text-gray-300">{title}</h4>
        <span class="shrink-0 font-mono text-xs text-gray-400">{meta}</span>
    </div>
{/snippet}

{#snippet add(song: Track)}
    <Tooltip content={access.queueLock ?? "Add to the queue"}>
        <button
            type="button"
            aria-busy={adding(song)}
            disabled={!!access.queueLock || adding(song)}
            class="flex size-8 shrink-0 items-center justify-center rounded-xl bg-white/10 text-gray-100 transition-colors hover:bg-white/20 disabled:opacity-40"
            onclick={() => send(song, false)}
        >
            {#if adding(song)}<SvgSpinners90RingWithBg class="size-4" />{:else}<MaterialSymbolsAddRounded class="size-5" />{/if}
        </button>
    </Tooltip>
{/snippet}

<section aria-labelledby="suggest-title" class="@container flex flex-col gap-1">
    <div class="flex min-h-10 items-center gap-2 px-2">
        <MaterialSymbolsAutoAwesomeRounded aria-hidden="true" class="size-5 shrink-0 text-gray-400" />
        <h3 id="suggest-title" class="shrink-0 font-display text-base font-semibold">You might like</h3>
        <span class="min-w-0 truncate font-mono text-xs text-gray-400">Not queued or played yet</span>
    </div>
    {#if suggestionsQuery.error && !found}
        <EmptyState
            tone="danger"
            compact
            title="Couldn't load suggestions"
            text={suggestionsQuery.error.message ?? "Square didn't answer. Try again in a moment."}
            retry={() => suggestionsQuery.refresh()}
        />
    {:else if !found}
        <TrackSkeleton label="Loading suggestions" />
    {:else if !top && !found.byArtist.length}
        <p class="px-2 text-sm text-gray-400">Everything like this song is queued or played already.</p>
    {:else}
        <div class="flex flex-col gap-4">
            {#if top}
                <section aria-label="Top pick" class="group relative isolate flex items-center gap-4 overflow-clip rounded-3xl bg-white/5 p-3">
                    {#if top.artworkUrl}
                        <img
                            src={top.artworkUrl}
                            alt=""
                            aria-hidden="true"
                            referrerpolicy="no-referrer"
                            class="pointer-events-none absolute inset-0 -z-10 size-full scale-150 object-cover opacity-30 blur-2xl"
                        />
                    {/if}
                    <Cover src={top.artworkUrl} lazy class="size-24 rounded-xl @md:size-32" />
                    <div class="flex min-w-0 flex-1 flex-col gap-0.5">
                        <span class="text-xs font-semibold text-accent">Top pick</span>
                        <span class="truncate font-display text-lg font-semibold @md:text-xl">{top.title}</span>
                        <span class="truncate text-sm text-gray-400">
                            {top.author} · <span class="font-mono text-xs">{top.isStream ? "Live" : time(top.lengthMs)}</span>
                        </span>
                        <div class="mt-2 flex gap-2">
                            <Tooltip content={cutLock}>
                                <button
                                    type="button"
                                    disabled={!!cutLock || playing(top)}
                                    class="ripple flex h-10 items-center gap-2 rounded-2xl bg-accent px-4 text-sm font-semibold text-cyan-950 transition-colors hover:bg-cyan-300 disabled:opacity-50 [&_svg]:size-5"
                                    {@attach ripple}
                                    onclick={() => send(top, true)}
                                >
                                    {#if playing(top)}<SvgSpinners90RingWithBg class="size-4!" />{:else}<MaterialSymbolsPlayArrowRounded />{/if}Play
                                </button>
                            </Tooltip>
                            <Tooltip content={access.queueLock}>
                                <button
                                    type="button"
                                    disabled={!!access.queueLock || adding(top)}
                                    class="ripple flex h-10 items-center justify-center gap-2 rounded-2xl bg-white/10 px-4 text-sm font-semibold transition-colors hover:bg-white/15 disabled:opacity-50 @max-md:w-10 @max-md:px-0 [&_svg]:size-5"
                                    {@attach ripple}
                                    onclick={() => send(top, false)}
                                >
                                    {#if adding(top)}<SvgSpinners90RingWithBg class="size-4!" />{:else}<MaterialSymbolsAddRounded />{/if}<span
                                        class="@max-md:sr-only"
                                    >
                                        Add
                                    </span>
                                </button>
                            </Tooltip>
                        </div>
                    </div>
                </section>
            {/if}

            {#if found.byArtist.length}
                <section aria-label="More by {found.artist}" class="flex flex-col gap-2">
                    {@render shelf(MaterialSymbolsArtistRounded, `More by ${found.artist}`, `${found.byArtist.length}`)}
                    <ScrollRow as="ul" class="gap-3 px-2">
                        {#each found.byArtist as song (song.identifier)}
                            <li class="group flex w-36 flex-col gap-2">
                                <CoverPlay
                                    src={song.artworkUrl}
                                    size="size-36"
                                    radius="rounded-2xl"
                                    big
                                    label={song.title}
                                    lock={cutLock}
                                    busy={playing(song)}
                                    onplay={() => send(song, true)}
                                />
                                <span class="flex items-start gap-1">
                                    <span class="flex min-w-0 flex-1 flex-col">
                                        <span class="line-clamp-2 text-sm leading-snug font-semibold">{song.title}</span>
                                        <span class="truncate text-xs text-gray-400">{song.isStream ? "Live" : time(song.lengthMs)}</span>
                                    </span>
                                    {@render add(song)}
                                </span>
                            </li>
                        {/each}
                    </ScrollRow>
                </section>
            {/if}

            {#if similar.length}
                <section aria-label="Similar songs" class="flex flex-col gap-1">
                    {@render shelf(MaterialSymbolsRadioRounded, "Similar songs", `${similar.length}`)}
                    <ol class="grid gap-1 @2xl:grid-cols-2 @2xl:gap-x-4">
                        {#each similar as song (song.identifier)}
                            <li class="group flex min-w-0 items-center gap-2 rounded-2xl p-2 transition-colors hover:bg-gray-800">
                                <TrackRow track={song} play={{ onplay: () => send(song, true), lock: cutLock, busy: playing(song) }}>
                                    {#snippet trailing()}
                                        <span class="flex shrink-0 items-center gap-2">
                                            <span class="font-mono text-xs text-gray-400 pointer-coarse:hidden">
                                                {song.isStream ? "Live" : time(song.lengthMs)}
                                            </span>
                                            {@render add(song)}
                                        </span>
                                    {/snippet}
                                </TrackRow>
                            </li>
                        {/each}
                    </ol>
                </section>
            {/if}
        </div>
    {/if}
</section>
