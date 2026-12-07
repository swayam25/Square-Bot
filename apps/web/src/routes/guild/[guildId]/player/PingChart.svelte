<script module lang="ts">
    import { AreaChart } from "layerchart";
    import type { ComponentProps } from "svelte";

    type ChartProps = ComponentProps<typeof AreaChart>["props"];

    const tooltip: NonNullable<ChartProps>["tooltip"] = {
        // Kept inside the chart: portaled to the body, it would sit under the popup that holds the chart
        root: { portal: false },
        header: { format: (at: Date) => at.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", second: "2-digit" }) },
    };
    const LINE = "stroke-2 [stroke-linejoin:round]";
    // LayerChart re-nests spread props, and a new object per render loops the page, so each state has its own
    const drawing: ChartProps = { area: { fillOpacity: 0.12, line: { class: LINE, draw: true } }, highlight: { lines: false }, tooltip };
    const drawn: ChartProps = { area: { fillOpacity: 0.12, line: { class: LINE } }, highlight: { lines: false }, tooltip };
    const SERIES = [{ key: "ms", label: "Ping", color: "var(--color-accent)" }];
    const PADDING = { top: 4, bottom: 2 };
</script>

<script lang="ts">
    import type { PingSample } from "@square/api-client";
    import { untrack } from "svelte";
    import { prefersReducedMotion } from "svelte/motion";

    let { samples }: { samples: PingSample[] } = $props();

    // LayerChart redraws the line on every data change, so the draw runs once on the opening samples and is then turned
    // off. The fill sends its own `introend` right away, hence the class check
    let settled = $state(false);
    const opening = untrack(() => samples);

    const shown = $derived(settled ? samples : opening);
    const data = $derived(shown.map((sample) => ({ at: new Date(sample.at), ms: sample.ms })));
    const yDomain = $derived([0, Math.max(40, ...shown.map((sample) => sample.ms)) * 1.5]);
</script>

<div class="size-full" onintroendcapture={(event) => (settled ||= (event.target as Element).classList.contains("lc-area-line"))}>
    <AreaChart
        {data}
        x="at"
        y="ms"
        series={SERIES}
        {yDomain}
        axis={false}
        grid={false}
        rule={false}
        padding={PADDING}
        props={settled || prefersReducedMotion.current ? drawn : drawing}
    />
</div>
