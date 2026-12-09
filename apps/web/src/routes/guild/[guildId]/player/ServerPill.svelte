<script lang="ts">
    import Mention from "#lib/components/discord/Mention.svelte";
    import GuildIcon from "#lib/components/ui/GuildIcon.svelte";
    import Popup from "#lib/components/ui/Popup.svelte";
    import * as music from "#lib/music/music.remote.ts";
    import type { PlayerState } from "@square/api-client";
    import { cubicOut } from "svelte/easing";
    import type { ClassValue } from "svelte/elements";
    import { prefersReducedMotion, Tween } from "svelte/motion";
    import MaterialSymbolsHeadsetOffRounded from "~icons/material-symbols/headset-off-rounded";
    import MaterialSymbolsSignalCellularAlt1BarRounded from "~icons/material-symbols/signal-cellular-alt-1-bar-rounded";
    import MaterialSymbolsSignalCellularAlt2BarRounded from "~icons/material-symbols/signal-cellular-alt-2-bar-rounded";
    import MaterialSymbolsSignalCellularAltOffRounded from "~icons/material-symbols/signal-cellular-alt-off-rounded";
    import MaterialSymbolsSignalCellularAltRounded from "~icons/material-symbols/signal-cellular-alt-rounded";
    import Listeners from "./Listeners.svelte";
    import PingChart from "./PingChart.svelte";

    let {
        guild,
        name,
        iconUrl,
        player,
        online,
        class: className,
    }: { guild: string; name: string; iconUrl: string | null | undefined; player: PlayerState; online: boolean; class?: ClassValue } = $props();

    // Lavalink's player update interval
    const REFRESH_MS = 5000;

    let open = $state(false);
    // Kept after the first open, so opening again shows the last stats right away while fresh ones load
    let opened = $state(false);
    // The closed popup stays mounted but hidden, where the chart would measure 0 wide and stretch out on the next open
    let chartWidth = $state(0);
    const inVoice = $derived(!!player.voiceChannelId);
    const ping = $derived(online && inVoice ? (player.pingMs ?? null) : null);
    const signal = $derived(
        ping === null
            ? null
            : ping <= 100
              ? { Icon: MaterialSymbolsSignalCellularAltRounded, tone: "text-emerald-400" }
              : ping <= 250
                ? { Icon: MaterialSymbolsSignalCellularAlt2BarRounded, tone: "text-amber-400" }
                : { Icon: MaterialSymbolsSignalCellularAlt1BarRounded, tone: "text-red-400" },
    );
    const shownPing = Tween.of(() => ping ?? 0, { duration: () => (prefersReducedMotion.current ? 0 : 400), easing: cubicOut });
    const status = $derived(
        !online
            ? { Icon: MaterialSymbolsSignalCellularAltOffRounded, tone: "text-amber-400", text: "Reconnecting to Square" }
            : !inVoice
              ? { Icon: MaterialSymbolsHeadsetOffRounded, tone: "text-gray-500", text: "Not in a voice channel" }
              : { ...(signal ?? { Icon: MaterialSymbolsSignalCellularAltRounded, tone: "text-gray-400" }), text: "In a voice channel" },
    );

    const voiceQuery = $derived(opened && online && inVoice ? music.voiceStats(guild) : null);
    const voice = $derived(voiceQuery?.current);
    const samples = $derived(voice?.pings ?? []);
    const stats = $derived.by(() => {
        if (samples.length < 2) return null;
        const values = samples.map((sample) => sample.ms);
        return [
            { label: "Low", ms: Math.min(...values) },
            { label: "Average", ms: Math.round(values.reduce((sum, ms) => sum + ms, 0) / values.length) },
            { label: "High", ms: Math.max(...values) },
        ];
    });
    const minutes = $derived(samples.length > 1 ? Math.max(1, Math.round((samples.at(-1)!.at - samples[0].at) / 60_000)) : 0);
    $effect(() => {
        if (!open || !voiceQuery) return;
        if (voiceQuery.current) void voiceQuery.refresh();
        const timer = setInterval(() => void voiceQuery.refresh(), REFRESH_MS);
        return () => clearInterval(timer);
    });

    const nerd = $derived([
        ["Channel bitrate", voice && (voice.bitrate ? `${Math.round(voice.bitrate / 1000)} kbps` : "Unknown")],
        ["Region", voice && (voice.region ?? "Automatic")],
        ["Voice server", voice && (voice.endpoint ?? "Unknown")],
    ]);
</script>

<div class={["flex h-10 min-w-0 items-center overflow-hidden rounded-2xl bg-white/10 backdrop-blur-xl", className]}>
    <Popup
        bind:open={
            () => open,
            (value) => {
                open = value;
                if (value) opened = true;
            }
        }
        title="Voice connection"
        contentClass="w-80"
        triggerClass="ripple flex h-10 min-w-0 items-center gap-2 pr-3 pl-1.5 outline-none transition-colors hover:bg-white/10 focus-visible:ring-2 focus-visible:ring-accent/60 focus-visible:ring-inset"
    >
        {#snippet trigger()}
            <GuildIcon src={iconUrl} {name} class="size-7 shrink-0 rounded-icon text-2xs" />
            <span class="max-w-36 truncate text-sm font-semibold md:max-xl:sr-only">{name}</span>
            <status.Icon aria-hidden="true" class={["size-5 shrink-0 transition-colors duration-300", status.tone]} />
            <span class="sr-only">{status.text}</span>
        {/snippet}
        <div class="flex flex-col gap-3">
            <div class="flex items-center gap-3 px-1 pt-1">
                <GuildIcon src={iconUrl} {name} class="size-10 shrink-0 rounded-icon text-sm" />
                <span class="flex min-w-0 flex-col">
                    <span class="truncate font-semibold">{name}</span>
                    <span class="truncate text-xs text-gray-400">
                        {#if online && inVoice && player.voiceChannelName}In <Mention
                                kind="voice"
                                name={player.voiceChannelName}
                            />{:else}{status.text}{/if}
                    </span>
                </span>
            </div>
            {#if online && inVoice}
                <div class="flex flex-col gap-2">
                    <div class="flex flex-col gap-3 rounded-2xl bg-white/5 p-3">
                        <div class="flex items-start justify-between gap-2">
                            <span class="flex min-w-0 flex-col">
                                <span class="text-sm font-medium">Voice ping</span>
                                <span class="text-xs text-gray-400">To Discord's voice server{minutes ? `, last ${minutes} min` : ""}</span>
                            </span>
                            {#if signal}
                                <span
                                    class={[
                                        "flex shrink-0 animate-fade-in items-center gap-1 font-mono text-sm font-semibold whitespace-nowrap tabular-nums transition-colors duration-300",
                                        signal.tone,
                                    ]}
                                >
                                    <signal.Icon aria-hidden="true" class="size-4" />{Math.round(shownPing.current)} ms
                                </span>
                            {:else}
                                <span class="h-5 w-16 skeleton rounded-md"></span>
                            {/if}
                        </div>
                        <div class="-mx-3 h-16" bind:clientWidth={chartWidth}>
                            {#if stats}
                                {#if chartWidth}<div class="size-full animate-fade-in"><PingChart {samples} /></div>{/if}
                            {:else if voice || voiceQuery?.error}
                                <p class="flex size-full animate-fade-in items-center justify-center text-xs text-gray-400">
                                    {voice ? "Collecting samples…" : "Couldn't load the ping history"}
                                </p>
                            {:else}
                                <span class="mx-3 block h-full skeleton rounded-xl"></span>
                            {/if}
                        </div>
                        <dl class="grid grid-cols-3 divide-x divide-white/10">
                            {#each ["Low", "Average", "High"] as label, index (label)}
                                <div class="flex flex-col items-center gap-0.5 py-1">
                                    <dt class="text-2xs text-gray-400">{label}</dt>
                                    <dd class="flex h-5 items-center font-mono text-sm tabular-nums">
                                        {#if stats}
                                            <span class="animate-fade-in">{stats[index].ms}<span class="text-xs text-gray-400"> ms</span></span>
                                        {:else}
                                            <span class="h-3 w-10 skeleton rounded-md"></span>
                                        {/if}
                                    </dd>
                                </div>
                            {/each}
                        </dl>
                    </div>
                    <div class="flex flex-col gap-3 rounded-2xl bg-white/5 p-3">
                        <span class="text-sm font-medium">Stats for nerds</span>
                        <dl class="flex flex-col gap-1">
                            {#each nerd as [label, value] (label)}
                                <div class="flex items-baseline justify-between gap-3 text-xs">
                                    <dt class="shrink-0 text-gray-400">{label}</dt>
                                    <dd class="min-w-0 text-right font-mono break-all">
                                        {#if value}
                                            <span class="animate-fade-in">{value}</span>
                                        {:else if voiceQuery?.error}
                                            Unknown
                                        {:else}
                                            <span class="inline-block h-3 w-20 skeleton rounded-md align-middle"></span>
                                        {/if}
                                    </dd>
                                </div>
                            {/each}
                        </dl>
                    </div>
                </div>
            {/if}
        </div>
    </Popup>
    {#if player.listenerCount}
        <span aria-hidden="true" class="h-5 w-px shrink-0 bg-white/15"></span>
        <Listeners listeners={player.listeners} count={player.listenerCount} />
    {/if}
</div>
