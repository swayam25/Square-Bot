<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Button from "#lib/components/ui/Button.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { time } from "#lib/format.ts";
    import * as music from "#lib/music/music.remote.ts";
    import type { Track } from "@square/api-client";
    import { SvelteSet } from "svelte/reactivity";
    import { fade } from "svelte/transition";
    import MaterialSymbolsAddRounded from "~icons/material-symbols/add-rounded";
    import MaterialSymbolsAutoplayRounded from "~icons/material-symbols/autoplay-rounded";
    import MaterialSymbolsRefreshRounded from "~icons/material-symbols/refresh-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";
    import { control, type Access } from "./player.ts";
    import TrackRow from "./TrackRow.svelte";

    let {
        guild,
        picks,
        refreshAt,
        access,
        lock,
        cutLock,
    }: { guild: string; picks: Track[]; refreshAt: number | null; access: Access; lock: string | null; cutLock: string | null } = $props();

    // The same song can be picked twice, hence which copy it is
    const keys = $derived.by(() => {
        const seen: Record<string, number> = {};
        return picks.map((track) => `${track.identifier}:${(seen[track.identifier] = (seen[track.identifier] ?? -1) + 1)}`);
    });
    let generation = $state(0);

    const busy = new SvelteSet<string>();
    async function run(key: string, action: () => ReturnType<typeof control>) {
        if (busy.has(key)) return;
        busy.add(key);
        await action();
        busy.delete(key);
    }
    const REFRESH = "refresh";

    let now = $state(Date.now());
    $effect(() => {
        if (!refreshAt) return;
        const until = refreshAt;
        now = Date.now();
        const timer = setInterval(() => {
            now = Date.now();
            if (now >= until) clearInterval(timer);
        }, 1000);
        return () => clearInterval(timer);
    });
    const cooldown = $derived(refreshAt ? Math.max(0, Math.ceil((refreshAt - now) / 1000)) : 0);
</script>

<section aria-labelledby="autoplay-title" class="flex flex-col gap-1">
    <div class="flex min-h-10 items-center gap-2 px-2">
        <MaterialSymbolsAutoplayRounded aria-hidden="true" class="size-5 shrink-0 text-gray-400" />
        <h3 id="autoplay-title" class="shrink-0 font-display text-base font-semibold">Autoplay</h3>
        <span class="min-w-0 truncate font-mono text-xs text-gray-400">Plays when the queue ends</span>
        {#if picks.length}
            <Tooltip content={lock ?? (cooldown ? `Refresh again in ${cooldown}s` : "Pick new songs")} class="ml-auto">
                <Button
                    variant="ghost"
                    icon
                    loading={busy.has(REFRESH)}
                    disabled={!!lock || cooldown > 0}
                    onclick={() =>
                        run(REFRESH, async () => {
                            const ok = await control(music.refreshAutoplay({ guild }));
                            if (ok) generation += 1;
                            return ok;
                        })}
                >
                    {#if !busy.has(REFRESH)}<MaterialSymbolsRefreshRounded />{/if}
                </Button>
            </Tooltip>
        {/if}
    </div>

    {#if picks.length}
        {#key generation}
            <ol class="flex flex-col gap-1" in:fade={{ duration: 200 }}>
                {#each picks as track, index (keys[index])}
                    {@const key = keys[index]}
                    {@const adding = busy.has(`add:${key}`)}
                    {@const at = { guild, index, identifier: track.identifier }}
                    <li class="group flex items-center gap-2 rounded-2xl p-2 transition-colors hover:bg-gray-800">
                        <TrackRow
                            {track}
                            play={{
                                onplay: () => run(`play:${key}`, () => control(music.playAutoplayPick(at), { announce: true })),
                                lock: cutLock,
                                busy: busy.has(`play:${key}`),
                            }}
                        >
                            {#snippet trailing()}
                                <span class="flex shrink-0 items-center gap-2">
                                    <span class="font-mono text-xs text-gray-400 pointer-coarse:hidden">
                                        {track.isStream ? "Live" : time(track.lengthMs)}
                                    </span>
                                    <Tooltip content={access.queueLock ?? "Add to the queue"}>
                                        <button
                                            type="button"
                                            aria-busy={adding}
                                            disabled={!!access.queueLock || adding}
                                            class="ripple flex size-8 shrink-0 items-center justify-center rounded-xl bg-white/10 text-gray-100 transition-colors hover:bg-white/20 disabled:opacity-40"
                                            {@attach ripple}
                                            onclick={() => run(`add:${key}`, () => control(music.queueAutoplayPick(at), { announce: true }))}
                                        >
                                            {#if adding}<SvgSpinners90RingWithBg class="size-4" />{:else}<MaterialSymbolsAddRounded
                                                    class="size-5"
                                                />{/if}
                                        </button>
                                    </Tooltip>
                                </span>
                            {/snippet}
                        </TrackRow>
                    </li>
                {/each}
            </ol>
        {/key}
    {:else}
        <p class="px-2 text-sm text-gray-400">Related songs get picked once the last song in the queue starts.</p>
    {/if}
</section>
