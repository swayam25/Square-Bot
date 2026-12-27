<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Island from "#lib/components/site/Island.svelte";
    import { overlays } from "#lib/components/ui/overlays.svelte.ts";
    import OverlayScrollbar from "#lib/components/ui/OverlayScrollbar.svelte";
    import Portal from "#lib/components/ui/Portal.svelte";
    import { Drawer } from "@ark-ui/svelte/drawer";
    import { type Snippet, untrack } from "svelte";
    import type { ClassValue } from "svelte/elements";

    let {
        open = $bindable(false),
        title,
        description,
        trigger,
        triggerClass,
        children,
        footer,
        dismissable = true,
        plain = false,
        disabled = false,
        class: className,
        finalFocus,
    }: {
        open?: boolean;
        title: string;
        description?: string;
        trigger?: Snippet;
        triggerClass?: ClassValue;
        children: Snippet;
        footer?: Snippet;
        dismissable?: boolean;
        plain?: boolean;
        disabled?: boolean;
        class?: ClassValue;
        finalFocus?: () => HTMLElement | null;
    } = $props();

    const id = $props.id();
    let content = $state<HTMLElement | null>(null);
    let body = $state<HTMLElement>();
    let layer = $state(50);
    let room = $state(0);

    const covers = $derived(open);
    $effect.pre(() => {
        if (!covers) return;
        const release = overlays.hold(id);
        layer = 50 + untrack(() => overlays.open);
        return release;
    });
</script>

<!-- A plain sheet focuses itself, not its first field, so a phone keyboard doesn't jump up while it slides in -->
<Drawer.Root
    bind:open
    closeOnEscape={dismissable}
    closeOnInteractOutside={dismissable}
    initialFocusEl={plain ? () => content : undefined}
    finalFocusEl={finalFocus}
>
    {#if trigger}
        <Drawer.Trigger class={triggerClass} {disabled} {@attach ripple}>{@render trigger()}</Drawer.Trigger>
    {/if}
    <Portal>
        <Drawer.Backdrop
            style="z-index: {layer}"
            class="fixed inset-0 bg-gray-950/60 backdrop-blur-sm data-[state=closed]:animate-fade-out data-[state=open]:animate-fade-in"
        />
        <Drawer.Positioner style="z-index: {layer}" class="fixed inset-x-0 bottom-0">
            <Drawer.Content
                bind:ref={content}
                style="--room: {room}px"
                class={[
                    "relative flex max-h-[calc(100dvh-max(7rem,var(--room)+1rem))] flex-col rounded-t-sheet bg-gray-900 pb-[env(safe-area-inset-bottom)] shadow-2xl shadow-black/50 transition-[max-height] duration-500 ease-smooth outline-none after:absolute after:inset-x-0 after:top-full after:h-dvh after:bg-gray-900 data-[state=closed]:animate-slide-down data-[state=open]:animate-slide-up",
                    className,
                ]}
            >
                <Island surface={id} bind:room />
                <Drawer.Grabber class="flex justify-center py-4">
                    <Drawer.GrabberIndicator class="h-1 w-12 rounded-full bg-white/20" />
                </Drawer.Grabber>
                <div class={plain ? "sr-only" : "flex flex-col gap-1 px-6 pb-3"}>
                    <Drawer.Title class="font-display text-xl font-semibold">{title}</Drawer.Title>
                    {#if description}
                        <Drawer.Description class="text-sm text-gray-400">{description}</Drawer.Description>
                    {/if}
                </div>
                {#if plain}
                    <div class="flex min-h-0 flex-1 flex-col">{@render children()}</div>
                {:else}
                    <div bind:this={body} class="min-h-0 flex-1 overflow-y-auto overscroll-contain px-6 pt-1 pb-6">{@render children()}</div>
                    <OverlayScrollbar viewport={body} />
                {/if}
                {#if footer}
                    <div class="flex flex-col-reverse gap-2 px-6 pb-6">{@render footer()}</div>
                {/if}
            </Drawer.Content>
        </Drawer.Positioner>
    </Portal>
</Drawer.Root>
