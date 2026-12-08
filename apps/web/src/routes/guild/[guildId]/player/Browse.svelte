<script lang="ts">
    import Button from "#lib/components/ui/Button.svelte";
    import OverlayScrollbar from "#lib/components/ui/OverlayScrollbar.svelte";
    import type { Track } from "@square/api-client";
    import { tick, untrack } from "svelte";
    import MaterialSymbolsArrowBackRounded from "~icons/material-symbols/arrow-back-rounded";
    import ArtistPage from "./ArtistPage.svelte";
    import { Sender, type BrowseNav, type BrowsePage } from "./browse.svelte.ts";
    import Home from "./Home.svelte";
    import ListPage from "./ListPage.svelte";
    import MoodPage from "./MoodPage.svelte";
    import { type Access } from "./player.ts";
    import SavedPage from "./SavedPage.svelte";

    let {
        guild,
        track,
        access,
        cutLock,
        contain,
        nav,
    }: {
        guild: string;
        track: Track | null | undefined;
        access: Access;
        cutLock: string | null;
        contain: string;
        nav: BrowseNav;
    } = $props();

    let scroller = $state<HTMLElement | null>(null);

    // Each page keeps where it was scrolled to, so going back lands where the member left it
    const scrolls: number[] = [];
    let depth = untrack(() => nav.stack.length);
    $effect.pre(() => {
        const next = nav.stack.length;
        untrack(() => {
            if (next > depth && scroller) scrolls[depth] = scroller.scrollTop;
            const top = next < depth ? (scrolls[next] ?? 0) : 0;
            depth = next;
            void tick().then(() => scroller?.scrollTo({ top }));
        });
    });

    // Under the player on narrow screens the panel can sit out of view, and a page opened from the search lands there
    $effect(() => {
        if (!scroller || nav.opens === nav.revealed) return;
        nav.revealed = nav.opens;
        scroller.scrollIntoView({ block: "nearest", behavior: "smooth" });
    });

    const sender = new Sender(() => guild);
    const open = (page: BrowsePage) => nav.open(page);
    // Playing now adds to the queue too, so the queue's lock holds as well
    const playLock = $derived(access.queueLock ?? cutLock);
    const backTo = $derived(nav.stack.at(-2)?.title ?? "Browse");
</script>

<div class="relative min-h-0 flex-1">
    <div bind:this={scroller} class={["@container size-full overflow-y-auto px-2 pt-1 pb-6 md:px-4", contain]}>
        <div class="flex flex-col gap-4">
            {#if nav.current}
                {@const page = nav.current}
                <Button variant="ghost" size="sm" class="w-fit max-w-full" onclick={() => nav.back()}>
                    <MaterialSymbolsArrowBackRounded /><span class="truncate">{backTo}</span>
                </Button>
                {#key nav.stack.length}
                    {#if page.kind === "artist"}
                        <ArtistPage {guild} {page} {sender} cutLock={playLock} queueLock={access.queueLock} onopen={open} />
                    {:else if page.kind === "saved"}
                        <SavedPage
                            {guild}
                            track={track?.identifier ?? ""}
                            {sender}
                            cutLock={playLock}
                            queueLock={access.queueLock}
                            dj={access.dj}
                            onback={() => nav.back()}
                        />
                    {:else if page.kind === "mood"}
                        <MoodPage {guild} {page} {sender} cutLock={playLock} onopen={open} />
                    {:else}
                        <ListPage {guild} {page} {sender} cutLock={playLock} queueLock={access.queueLock} onopen={open} />
                    {/if}
                {/key}
            {:else}
                <Home {guild} {track} {access} {sender} {playLock} onopen={open} />
            {/if}
        </div>
    </div>
    <OverlayScrollbar viewport={scroller} inset={16} />
</div>
