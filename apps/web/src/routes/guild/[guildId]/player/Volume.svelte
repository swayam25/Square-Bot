<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Popup from "#lib/components/ui/Popup.svelte";
    import Slider from "#lib/components/ui/Slider.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import * as music from "#lib/music/music.remote.ts";
    import type { PlayerState } from "@square/api-client";
    import MaterialSymbolsVolumeDownRounded from "~icons/material-symbols/volume-down-rounded";
    import MaterialSymbolsVolumeMuteRounded from "~icons/material-symbols/volume-mute-rounded";
    import MaterialSymbolsVolumeOffRounded from "~icons/material-symbols/volume-off-rounded";
    import MaterialSymbolsVolumeUpRounded from "~icons/material-symbols/volume-up-rounded";
    import { control } from "./player.ts";

    let { guild, player, lock = null, inline = false }: { guild: string; player: PlayerState; lock?: string | null; inline?: boolean } = $props();

    let volume = $derived(player.volume);
    let restore = $state(100);
    $effect(() => {
        if (player.volume > 0) restore = player.volume;
    });
    const Icon = $derived(
        volume === 0
            ? MaterialSymbolsVolumeOffRounded
            : volume < 50
              ? MaterialSymbolsVolumeMuteRounded
              : volume <= 100
                ? MaterialSymbolsVolumeDownRounded
                : MaterialSymbolsVolumeUpRounded,
    );

    async function set(next: number) {
        volume = next;
        if (!(await control(music.setVolume({ guild, volume: next })))) volume = player.volume;
    }
</script>

{#snippet row()}
    <div class="flex items-center gap-2">
        <Tooltip content={lock ?? (volume === 0 ? "Unmute" : "Mute")}>
            <button
                type="button"
                aria-pressed={volume === 0}
                disabled={!!lock}
                class={[
                    "ripple flex size-10 shrink-0 items-center justify-center rounded-2xl transition-colors disabled:opacity-40 [&_svg]:size-5",
                    volume === 0 ? "text-red-400 hover:bg-red-400/10" : "text-gray-300 hover:bg-white/10 hover:text-gray-50",
                ]}
                {@attach ripple}
                onclick={() => set(volume === 0 ? restore : 0)}
            >
                <Icon />
            </button>
        </Tooltip>
        <Slider label="Volume" min={0} max={200} disabled={!!lock} bind:value={volume} onchange={set} class="flex-1" />
        <span class="w-11 shrink-0 text-right font-mono text-xs text-gray-400">{volume}%</span>
    </div>
{/snippet}

{#if inline}
    {@render row()}
{:else}
    <Tooltip content={lock}>
        <Popup
            title="Volume"
            placement="top-start"
            contentClass="w-72"
            disabled={!!lock}
            triggerClass={[
                "ripple flex h-10 items-center gap-2 rounded-2xl px-3 transition-colors disabled:opacity-40 [&_svg]:size-5",
                volume === 0 ? "bg-red-400/10 text-red-400 hover:bg-red-400/20" : "bg-white/10 hover:bg-white/15",
            ]}
        >
            {#snippet trigger()}<Icon /><span class="sr-only">Volume</span><span class="font-mono text-sm">{volume}%</span>{/snippet}
            <div class="p-1">{@render row()}</div>
        </Popup>
    </Tooltip>
{/if}
