<script lang="ts">
    import { barsAt } from "#lib/music/bars.ts";
    import type { ClassValue } from "svelte/elements";

    let {
        value,
        seed,
        playing = true,
        live = false,
        label = "Seek",
        valuetext,
        step = 0.05,
        hint,
        onseek,
        seeking = $bindable(null),
        class: className,
    }: {
        value: number;
        seed: string | null;
        playing?: boolean;
        live?: boolean;
        label?: string;
        valuetext?: string;
        step?: number;
        hint?: (value: number) => string;
        onseek?: (value: number) => void;
        seeking?: number | null;
        class?: ClassValue;
    } = $props();

    const BAR = 3;
    const GAP = 2;
    const MIN = 4;

    let root = $state<HTMLDivElement>();
    let width = $state(0);
    let height = $state(0);
    let hover = $state<number | null>(null);

    const clamp = (n: number) => Math.max(0, Math.min(1, n));
    const seekable = $derived(!!onseek && !live && !!seed);
    const count = $derived(Math.max(0, Math.floor((width + GAP) / (BAR + GAP))));
    const levels = $derived(seed ? barsAt(seed, count) : Array<number>(count).fill(0));
    const pitch = $derived(count > 1 ? (width - BAR) / (count - 1) : 0);
    const shown = $derived(live ? 1 : clamp(seeking ?? value));
    const resting = $derived(!!seed && !live && !playing && seeking === null);
    const pointer = $derived(seeking ?? hover);

    function at(event: PointerEvent) {
        const rect = root!.getBoundingClientRect();
        return clamp((event.clientX - rect.left) / rect.width);
    }

    function release() {
        if (seeking === null) return;
        onseek?.(seeking);
        seeking = null;
    }

    function onkeydown(event: KeyboardEvent) {
        const moves: Record<string, number> = { ArrowLeft: -step, ArrowDown: -step, ArrowRight: step, ArrowUp: step, Home: -1, End: 1 };
        if (!(event.key in moves)) return;
        event.preventDefault();
        onseek?.(clamp(value + moves[event.key]));
    }

    // Snapped to device pixels, so 60 updates a second only touch the DOM when the edge moves. Each touch costs more on a long queue.
    const cut = (to: number) => {
        const dpr = window.devicePixelRatio || 1;
        return `inset(0 ${Math.round((1 - to) * width * dpr) / dpr}px 0 0)`;
    };
</script>

{#snippet layer(fill: string, to: number)}
    <svg {width} {height} class={["absolute inset-0", fill]} style:clip-path={cut(to)} aria-hidden="true">
        {#each levels as level, i (i)}
            {@const h = MIN + level * (height - MIN)}
            <rect x={i * pitch} y={(height - h) / 2} width={BAR} height={h} rx={BAR / 2} />
        {/each}
    </svg>
{/snippet}

{#snippet bars()}
    <div
        bind:clientWidth={width}
        bind:clientHeight={height}
        class={[
            "pointer-events-none absolute inset-0 transition-transform duration-400 ease-spring motion-reduce:transition-none",
            resting && "scale-y-50",
        ]}
    >
        {#if width && height}
            {@render layer("fill-white/20", 1)}
            {#if seekable && hover !== null && seeking === null && hover > shown}{@render layer("fill-white/40", hover)}{/if}
            {@render layer("fill-gray-100", shown)}
        {/if}
    </div>
{/snippet}

{#if seekable}
    <div
        bind:this={root}
        role="slider"
        tabindex="0"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(shown * 100)}
        aria-valuetext={valuetext}
        class={[
            "relative h-10 cursor-pointer touch-pan-y outline-none select-none",
            "before:absolute before:-inset-x-2 before:inset-y-0 focus-visible:before:rounded-xl focus-visible:before:outline-2 focus-visible:before:outline-accent",
            className,
        ]}
        onpointermove={(event) => {
            if (event.pointerType === "mouse") hover = at(event);
            if (seeking !== null) seeking = at(event);
        }}
        onpointerleave={() => (hover = null)}
        onpointerdown={(event) => {
            if (event.button !== 0) return;
            root!.setPointerCapture(event.pointerId);
            seeking = at(event);
        }}
        onpointerup={release}
        onpointercancel={() => (seeking = null)}
        {onkeydown}
    >
        {@render bars()}
        {#if hint && pointer !== null}
            <span
                aria-hidden="true"
                class="pointer-events-none absolute bottom-full mb-2 -translate-x-1/2 rounded-xl bg-gray-700 px-3 py-1.5 font-mono text-xs font-medium text-gray-100 shadow-xl shadow-black/50"
                style:left="clamp(1.5rem, {pointer * 100}%, calc(100% - 1.5rem))"
            >
                {hint(pointer)}
            </span>
        {/if}
    </div>
{:else}
    <div class={["relative h-10", className]} aria-hidden="true">{@render bars()}</div>
{/if}
