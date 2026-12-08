<script lang="ts" generics="P, T">
    import { visible } from "#lib/attachments/visible.ts";
    import Button from "#lib/components/ui/Button.svelte";
    import type { ComponentProps } from "svelte";
    import MaterialSymbolsRefreshRounded from "~icons/material-symbols/refresh-rounded";
    import type { Pager } from "./pager.svelte.ts";
    import TrackSkeleton from "./TrackSkeleton.svelte";

    let {
        pager,
        failure = "Couldn't load more songs.",
        skeleton,
    }: {
        pager: Pager<P, T>;
        failure?: string;
        skeleton: Omit<ComponentProps<typeof TrackSkeleton>, "label">;
    } = $props();

    let retrying = $state(false);
    async function retry() {
        if (!pager.failed) return;
        retrying = true;
        try {
            await pager.failed.refresh();
        } finally {
            retrying = false;
        }
    }
</script>

{#if pager.more}
    <!-- Remounts once a page lands, so a jump straight to the end keeps loading -->
    <div aria-hidden="true" class="h-px" {@attach visible(pager.loadMore)}></div>
{/if}
{#if pager.fetching}
    <TrackSkeleton label="Loading more songs" count={2} {...skeleton} />
{:else if pager.failed}
    <p class="flex items-center gap-3 px-2 text-sm text-gray-400">
        {failure}
        <Button size="sm" loading={retrying} onclick={retry}>
            {#if !retrying}<MaterialSymbolsRefreshRounded />{/if}{retrying ? "Trying…" : "Try again"}
        </Button>
    </p>
{/if}
