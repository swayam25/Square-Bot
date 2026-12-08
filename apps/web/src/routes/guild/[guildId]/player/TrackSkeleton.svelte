<script lang="ts">
    // What sits after the text in the real rows: the length, an add button, the drag handle, or the phone's menu button
    type End = "time" | "add" | "handle" | "menu";

    let {
        label,
        count = 8,
        end = ["time"],
        compact = false,
        columns = false,
        numbered = false,
    }: {
        label: string;
        count?: number;
        end?: End[];
        compact?: boolean;
        columns?: boolean;
        numbered?: boolean;
    } = $props();

    const WIDTHS = [64, 48, 72, 56, 40, 68, 52, 60];
</script>

<ul aria-label={label} aria-busy="true" class={["grid gap-1", columns && "@2xl:grid-cols-2 @2xl:gap-x-4"]}>
    {#each { length: count }, i (i)}
        <li class={["flex items-center **:[animation-delay:inherit]", compact ? "h-14 gap-3 px-2" : "gap-2 p-2"]} style:animation-delay="{i * 80}ms">
            {#if numbered}<span class="flex w-6 shrink-0 justify-center"><span class="h-3 w-3 skeleton rounded-md"></span></span>{/if}
            <span class={["shrink-0 skeleton rounded-xl", compact ? "size-10" : "size-12"]}></span>
            <span class="flex min-w-0 flex-1 flex-col gap-2">
                <span class="h-4 skeleton rounded-md" style:width="{WIDTHS[i % WIDTHS.length]}%"></span>
                <span class="h-3 w-1/3 skeleton rounded-md"></span>
            </span>
            {#each end as kind (kind)}
                {#if kind === "time"}
                    <span class="h-3 w-8 shrink-0 skeleton rounded-md pointer-coarse:hidden"></span>
                {:else if kind === "add"}
                    <span class="size-8 shrink-0 skeleton rounded-xl"></span>
                {:else if kind === "menu"}
                    <span class="size-8 shrink-0 skeleton rounded-xl md:hidden"></span>
                {:else}
                    <span class="flex h-12 w-8 shrink-0 items-center justify-center"><span class="size-5 skeleton rounded-md"></span></span>
                {/if}
            {/each}
        </li>
    {/each}
</ul>
