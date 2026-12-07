<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Drawer from "#lib/components/ui/Drawer.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import * as music from "#lib/music/music.remote.ts";
    import type { PlayerState } from "@square/api-client";
    import type { ClassValue } from "svelte/elements";
    import MaterialSymbolsAutoplayRounded from "~icons/material-symbols/autoplay-rounded";
    import MaterialSymbolsFullscreenRounded from "~icons/material-symbols/fullscreen-rounded";
    import MaterialSymbolsHistoryRounded from "~icons/material-symbols/history-rounded";
    import MaterialSymbolsMoreHorizRounded from "~icons/material-symbols/more-horiz-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";
    import { control } from "./player.ts";
    import Stop from "./Stop.svelte";
    import Volume from "./Volume.svelte";

    let {
        guild,
        player,
        lock,
        idle,
        triggerClass,
        onhistory,
        onzen,
    }: {
        guild: string;
        player: PlayerState;
        lock: string | null;
        idle: string | null;
        triggerClass: ClassValue;
        onhistory: () => void;
        onzen: () => void;
    } = $props();

    let open = $state(false);
    let busy = $state(false);
    async function autoplay() {
        busy = true;
        await control(music.setAutoplay({ guild, enabled: !player.autoplay }));
        busy = false;
    }

    const tile = (on = false) => [
        "ripple flex h-20 w-full flex-col items-start justify-between rounded-3xl p-4 text-sm font-medium transition-colors disabled:opacity-40 [&_svg]:size-6",
        on ? "bg-accent/20 text-cyan-300" : "bg-gray-800 hover:bg-gray-700",
    ];
</script>

<Drawer bind:open title="More" {triggerClass}>
    {#snippet trigger()}<MaterialSymbolsMoreHorizRounded />More{/snippet}
    <div class="flex flex-col gap-4">
        <Volume {guild} {player} lock={idle} inline />
        <div class="grid grid-cols-3 gap-2">
            <Tooltip content={idle} class="w-full">
                <button
                    type="button"
                    aria-pressed={player.autoplay}
                    aria-busy={busy}
                    disabled={!!idle || busy}
                    class={tile(player.autoplay)}
                    {@attach ripple}
                    onclick={autoplay}
                >
                    {#if busy}<SvgSpinners90RingWithBg />{:else}<MaterialSymbolsAutoplayRounded />{/if}Autoplay
                </button>
            </Tooltip>
            <button
                type="button"
                aria-haspopup="dialog"
                class={tile()}
                {@attach ripple}
                onclick={() => {
                    open = false;
                    onhistory();
                }}
            >
                <MaterialSymbolsHistoryRounded />History
            </button>
            <Tooltip content={player.track ? null : "Nothing is playing"} class="w-full">
                <button
                    type="button"
                    aria-haspopup="dialog"
                    disabled={!player.track}
                    class={tile()}
                    {@attach ripple}
                    onclick={() => {
                        open = false;
                        onzen();
                    }}
                >
                    <MaterialSymbolsFullscreenRounded />Full screen
                </button>
            </Tooltip>
        </div>
        {#if player.track}<Stop {guild} {lock} wide />{/if}
    </div>
</Drawer>
