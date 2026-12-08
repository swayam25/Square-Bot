<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Cover from "#lib/components/ui/Cover.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import type { ClassValue } from "svelte/elements";
    import MaterialSymbolsPlayArrowRounded from "~icons/material-symbols/play-arrow-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";

    // Hover follows the nearest `group`, not a listbox's selected option, which stays selected after hover and would show two buttons.
    let {
        src,
        size,
        radius,
        label,
        lock = null,
        busy = false,
        focusable = true,
        big = false,
        onplay,
        class: className,
    }: {
        src: string | null | undefined;
        size: string;
        radius: string;
        label: string;
        lock?: string | null;
        busy?: boolean;
        // Off inside a combobox, where the arrow keys own the options and Shift Enter plays
        focusable?: boolean;
        big?: boolean;
        onplay: () => void;
        class?: ClassValue;
    } = $props();
</script>

<span
    class={[
        "relative flex shrink-0 transition-transform duration-300 ease-out will-change-transform group-hover:scale-108 motion-reduce:transition-none",
        className,
    ]}
>
    <Cover {src} lazy class={[size, radius]} />
    <Tooltip content={lock}>
        <button
            type="button"
            tabindex={focusable ? undefined : -1}
            aria-label="Play {label} now"
            aria-busy={busy}
            disabled={!!lock || busy}
            class={[
                "ripple flex items-center justify-center transition-[opacity,translate,background-color] duration-300 ease-out group-hover:opacity-100 focus-visible:opacity-100 disabled:cursor-not-allowed motion-reduce:transition-none pointer-coarse:opacity-100",
                big
                    ? "absolute right-2 bottom-2 size-10 translate-y-1 rounded-2xl bg-accent text-cyan-950 shadow-lg shadow-black/40 group-hover:translate-y-0 hover:bg-cyan-300 focus-visible:translate-y-0 pointer-coarse:translate-y-0 [&_svg]:size-6"
                    : ["absolute inset-0 bg-black/50 text-white [&_svg]:size-6", radius],
                busy ? "translate-y-0 opacity-100" : "opacity-0",
            ]}
            {@attach ripple}
            onclick={onplay}
        >
            {#if busy}<SvgSpinners90RingWithBg class="size-5!" />{:else}<MaterialSymbolsPlayArrowRounded />{/if}
        </button>
    </Tooltip>
</span>
