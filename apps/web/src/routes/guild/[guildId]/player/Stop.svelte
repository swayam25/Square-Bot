<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import * as music from "#lib/music/music.remote.ts";
    import MaterialSymbolsStopRounded from "~icons/material-symbols/stop-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";
    import { control } from "./player.ts";

    let { guild, lock = null, wide = false }: { guild: string; lock?: string | null; wide?: boolean } = $props();

    let busy = $state(false);
    async function stop() {
        busy = true;
        await control(music.stopPlayer({ guild }));
        busy = false;
    }
</script>

<Tooltip content={lock} class={[wide && "w-full"]}>
    <button
        type="button"
        aria-busy={busy}
        disabled={!!lock || busy}
        class={[
            "ripple flex items-center justify-center gap-2 bg-red-400/10 text-sm font-medium text-red-400 transition-colors hover:bg-red-400/20 disabled:opacity-40 [&_svg]:size-5",
            wide ? "h-12 w-full rounded-control-lg" : "h-10 rounded-2xl px-4",
        ]}
        {@attach ripple}
        onclick={stop}
    >
        {#if busy}<SvgSpinners90RingWithBg />{:else}<MaterialSymbolsStopRounded />{/if}{wide ? "Stop and leave" : "Stop"}
    </button>
</Tooltip>
