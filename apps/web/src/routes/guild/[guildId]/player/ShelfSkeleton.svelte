<script lang="ts">
    import HeadingSkeleton from "./HeadingSkeleton.svelte";

    let { width = "w-36", round = false, count = 6 }: { width?: string; round?: boolean; count?: number } = $props();
</script>

<div aria-hidden="true" class="flex flex-col gap-2">
    <HeadingSkeleton {width} />
    <div class="flex gap-3 overflow-hidden px-2">
        {#each { length: count }, i (i)}
            <span class={["flex w-36 shrink-0 flex-col gap-2", round && "items-center"]}>
                <span class={["size-36 skeleton", round ? "rounded-icon" : "rounded-2xl"]}></span>
                <span class="h-4 w-4/5 skeleton rounded-md"></span>
                <span class="h-3 w-10 skeleton rounded-md"></span>
            </span>
        {/each}
    </div>
</div>
