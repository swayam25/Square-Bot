<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import BarProgress from "#lib/components/ui/BarProgress.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { time } from "#lib/format.ts";
    import * as music from "#lib/music/music.remote.ts";
    import type { PlayerState } from "@square/api-client";
    import MaterialSymbolsAutoplayRounded from "~icons/material-symbols/autoplay-rounded";
    import MaterialSymbolsFullscreenRounded from "~icons/material-symbols/fullscreen-rounded";
    import MaterialSymbolsPauseRounded from "~icons/material-symbols/pause-rounded";
    import MaterialSymbolsPlayArrowRounded from "~icons/material-symbols/play-arrow-rounded";
    import MaterialSymbolsRepeatOneRounded from "~icons/material-symbols/repeat-one-rounded";
    import MaterialSymbolsRepeatRounded from "~icons/material-symbols/repeat-rounded";
    import MaterialSymbolsShuffleRounded from "~icons/material-symbols/shuffle-rounded";
    import MaterialSymbolsSkipNextRounded from "~icons/material-symbols/skip-next-rounded";
    import MaterialSymbolsSkipPreviousRounded from "~icons/material-symbols/skip-previous-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";
    import Equalizer from "./Equalizer.svelte";
    import { control, locked, skipping, type Access } from "./player.ts";
    import Volume from "./Volume.svelte";

    let {
        guild,
        player,
        position,
        seeking = $bindable(null),
        onseek,
        access,
        queued,
        compact = false,
        onzen,
    }: {
        guild: string;
        player: PlayerState;
        access: Access;
        queued: number;
        position: number;
        seeking?: number | null;
        onseek: (ms: number) => void;
        compact?: boolean;
        onzen: () => void;
    } = $props();

    const track = $derived(player.track);
    const playing = $derived(!!track && !player.paused);
    const lock = $derived(locked(access));
    // The bot refuses these with nothing playing, and shuffle and queue looping also need songs waiting
    const idle = $derived(lock ?? (track ? null : "Nothing is playing"));
    const shuffleLock = $derived(idle ?? (queued ? null : "Add songs to the queue first"));
    const skip = $derived(skipping(player, access));
    const skipLabel = $derived(skip.now ? "Next" : player.vote ? "Vote to skip" : "Start a vote to skip");
    type Action = "previous" | "pause" | "next" | "shuffle" | "loop" | "autoplay";
    let busy = $state<Action | null>(null);
    async function act(action: Action, run: () => ReturnType<typeof control>) {
        if (busy) return;
        busy = action;
        await run();
        busy = null;
    }
    const blocked = (action: Action) => busy !== null && busy !== action;

    const loopNext = $derived(player.loop === "off" ? (queued ? "queue" : "track") : player.loop === "queue" ? "track" : "off");
    const LOOP_LABEL = { off: "Loop off", queue: "Looping the queue", track: "Looping this track" } as const;

    const side = $derived(compact ? "size-12 rounded-control-lg [&_svg]:size-6" : "size-10 rounded-2xl [&_svg]:size-5");
    const skipSize = $derived(compact ? "size-14 rounded-3xl [&_svg]:size-8" : "size-12 rounded-control-lg [&_svg]:size-7");
    const toggle = (on: boolean) => [
        "ripple flex shrink-0 items-center justify-center transition-colors disabled:opacity-40",
        side,
        on ? "bg-accent/10 text-accent hover:bg-accent/20" : "text-gray-400 hover:bg-white/10 hover:text-gray-100",
    ];
    const step = $derived([
        "ripple flex shrink-0 items-center justify-center text-gray-100 transition-colors hover:bg-white/10 disabled:opacity-40",
        skipSize,
    ]);
</script>

{#snippet progress()}
    {#if track && !track.isStream}
        <BarProgress
            value={track.lengthMs ? position / track.lengthMs : 0}
            seed={track.identifier}
            playing={!player.paused}
            bind:seeking
            step={5000 / Math.max(track.lengthMs, 1)}
            valuetext="{time(position)} of {time(track.lengthMs)}"
            hint={(value) => time(value * track.lengthMs)}
            onseek={lock ? undefined : (value) => onseek(Math.round(value * track.lengthMs))}
        />
    {:else}
        <BarProgress value={track ? 1 : 0} seed={track?.identifier ?? null} live={!!track} {playing} />
    {/if}
{/snippet}

<section aria-label="Player controls" class={["flex w-full shrink-0 flex-col", compact ? "gap-4" : "mx-auto max-w-lg gap-6"]}>
    <div class="flex flex-col gap-2">
        {@render progress()}
        <div class="flex justify-between font-mono text-xs text-gray-400">
            {#if track}
                <span class={[seeking !== null && "text-accent"]}>{time(seeking === null ? position : seeking * track.lengthMs)}</span>
            {:else}
                <span>0:00</span>
            {/if}
            <span class={[track?.isStream && "font-semibold text-red-400"]}>{track ? (track.isStream ? "Live" : time(track.lengthMs)) : "0:00"}</span>
        </div>
    </div>

    <div class={["flex items-center", compact ? "justify-between" : "justify-center gap-4"]}>
        <Tooltip content={shuffleLock ?? (player.shuffle ? "Shuffle on" : "Shuffle off")}>
            <button
                type="button"
                aria-pressed={player.shuffle}
                aria-busy={busy === "shuffle"}
                disabled={!!shuffleLock || blocked("shuffle")}
                class={toggle(player.shuffle)}
                {@attach ripple}
                onclick={() => act("shuffle", () => control(music.setShuffle({ guild, enabled: !player.shuffle })))}
            >
                {#if busy === "shuffle"}<SvgSpinners90RingWithBg />{:else}<MaterialSymbolsShuffleRounded />{/if}
            </button>
        </Tooltip>

        <Tooltip content={(track && lock) || "Previous"}>
            <button
                type="button"
                aria-busy={busy === "previous"}
                disabled={!track || !!lock || blocked("previous")}
                class={step}
                {@attach ripple}
                onclick={() => act("previous", () => control(music.previousTrack({ guild })))}
            >
                {#if busy === "previous"}<SvgSpinners90RingWithBg class="size-6!" />{:else}<MaterialSymbolsSkipPreviousRounded />{/if}
            </button>
        </Tooltip>

        <Tooltip content={(track && lock) || (playing ? "Pause" : "Play")}>
            <button
                type="button"
                aria-busy={busy === "pause"}
                disabled={!track || !!lock || blocked("pause")}
                class={[
                    "ripple flex items-center justify-center bg-accent text-cyan-950 shadow-[0_8px_32px_-8px] shadow-accent/50 hover:bg-cyan-300 disabled:opacity-40 disabled:shadow-none",
                    "transition-[border-radius,background-color] duration-400 ease-spring",
                    compact ? "size-18 [&_svg]:size-9" : "size-16 [&_svg]:size-8",
                    playing ? (compact ? "rounded-sheet" : "rounded-card") : compact ? "rounded-3xl" : "rounded-2xl",
                ]}
                {@attach ripple}
                onclick={() => act("pause", () => control(music.setPaused({ guild, paused: !player.paused })))}
            >
                {#if busy === "pause"}<SvgSpinners90RingWithBg class="size-6!" />{:else if playing}<MaterialSymbolsPauseRounded
                    />{:else}<MaterialSymbolsPlayArrowRounded />{/if}
            </button>
        </Tooltip>

        <Tooltip content={(track && skip.lock) || skipLabel}>
            <!-- The badge sits beside the button, which clips anything outside it for the ripple -->
            <span class="relative flex">
                <button
                    type="button"
                    aria-busy={busy === "next"}
                    disabled={!track || !!skip.lock || blocked("next")}
                    class={step}
                    {@attach ripple}
                    onclick={() => act("next", () => control(music.skipTrack({ guild })))}
                >
                    {#if busy === "next"}<SvgSpinners90RingWithBg class="size-6!" />{:else}<MaterialSymbolsSkipNextRounded />{/if}
                </button>
                {#if player.vote}
                    <span
                        aria-hidden="true"
                        class="pointer-events-none absolute -top-1 -right-2 rounded-md bg-accent px-1.5 font-mono text-2xs leading-4 font-semibold text-cyan-950"
                    >
                        {player.vote.voterIds.length}/{player.vote.needed}
                    </span>
                {/if}
            </span>
        </Tooltip>

        <Tooltip content={idle ?? LOOP_LABEL[player.loop]}>
            <button
                type="button"
                aria-pressed={player.loop !== "off"}
                aria-busy={busy === "loop"}
                disabled={!!idle || blocked("loop")}
                class={toggle(player.loop !== "off")}
                {@attach ripple}
                onclick={() => act("loop", () => control(music.setLoop({ guild, mode: loopNext })))}
            >
                {#if busy === "loop"}<SvgSpinners90RingWithBg />{:else if player.loop === "track"}<MaterialSymbolsRepeatOneRounded
                    />{:else}<MaterialSymbolsRepeatRounded />{/if}
            </button>
        </Tooltip>
    </div>

    {#if !compact}
        <div class="flex flex-wrap items-center justify-center gap-2">
            <Volume {guild} {player} lock={idle} />
            <Tooltip content={idle}>
                <button
                    type="button"
                    aria-pressed={player.autoplay}
                    aria-busy={busy === "autoplay"}
                    disabled={!!idle || blocked("autoplay")}
                    class={[
                        "ripple flex h-10 items-center gap-2 rounded-2xl px-3 text-sm font-medium transition-colors disabled:opacity-40 [&_svg]:size-5",
                        player.autoplay ? "bg-accent/20 text-cyan-300 hover:bg-accent/30" : "bg-white/10 hover:bg-white/15",
                    ]}
                    {@attach ripple}
                    onclick={() => act("autoplay", () => control(music.setAutoplay({ guild, enabled: !player.autoplay })))}
                >
                    {#if busy === "autoplay"}<SvgSpinners90RingWithBg />{:else}<MaterialSymbolsAutoplayRounded />{/if}Autoplay
                </button>
            </Tooltip>
            <Equalizer {guild} {player} lock={idle} />
            <Tooltip content={track ? "Full screen" : "Nothing is playing"}>
                <button
                    type="button"
                    aria-haspopup="dialog"
                    disabled={!track}
                    class="ripple flex size-10 items-center justify-center rounded-2xl bg-white/10 transition-colors hover:bg-white/15 disabled:opacity-40 [&_svg]:size-5"
                    {@attach ripple}
                    onclick={onzen}
                >
                    <MaterialSymbolsFullscreenRounded />
                </button>
            </Tooltip>
        </div>
    {/if}
</section>
