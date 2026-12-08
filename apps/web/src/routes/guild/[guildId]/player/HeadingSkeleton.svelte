<script lang="ts">
    let { width = "w-32" }: { width?: string } = $props();
</script>

<div aria-hidden="true" class="flex h-10 items-center gap-2 px-2">
    <span class="size-5 shrink-0 skeleton rounded-md"></span>
    <span class={["h-4 skeleton rounded-md", width]}></span>
    <span class="h-3 w-6 skeleton rounded-md"></span>
</div>
