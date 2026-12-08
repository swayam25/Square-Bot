<script lang="ts">
    import type { Component, Snippet } from "svelte";

    let {
        id,
        icon: Icon,
        title,
        meta,
        action,
        children,
    }: { id: string; icon: Component; title: string; meta?: string | number; action?: Snippet; children: Snippet } = $props();
</script>

<section aria-labelledby={id} class="flex flex-col gap-2">
    <div class="flex min-h-10 items-center gap-2 px-2">
        <Icon aria-hidden="true" class="size-5 shrink-0 text-gray-400" />
        <h3 {id} class="min-w-0 truncate font-display text-base font-semibold">{title}</h3>
        {#if meta !== undefined}<span class="shrink-0 font-mono text-xs text-gray-400">{meta}</span>{/if}
        {#if action}<div class="ml-auto shrink-0">{@render action()}</div>{/if}
    </div>
    {@render children()}
</section>
