<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Island from "#lib/components/site/Island.svelte";
    import Drawer from "#lib/components/ui/Drawer.svelte";
    import { overlays } from "#lib/components/ui/overlays.svelte.ts";
    import OverlayScrollbar from "#lib/components/ui/OverlayScrollbar.svelte";
    import Portal from "#lib/components/ui/Portal.svelte";
    import { mobile } from "#lib/media.ts";
    import { Dialog } from "@ark-ui/svelte/dialog";
    import type { Snippet } from "svelte";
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
    }: {
        open?: boolean;
        title: string;
        description?: string;
        trigger?: Snippet;
        triggerClass?: ClassValue;
        children: Snippet;
        footer?: Snippet;
        dismissable?: boolean;
    } = $props();

    const id = $props.id();
    let body = $state<HTMLElement>();
    let room = $state(0);

    const covers = $derived(open && !mobile.current);
    $effect(() => {
        if (covers) return overlays.hold(id);
    });
</script>

{#if mobile.current}
    <Drawer bind:open {title} {description} {trigger} {triggerClass} {children} {footer} {dismissable} />
{:else}
    <Dialog.Root bind:open closeOnEscape={dismissable} closeOnInteractOutside={dismissable}>
        {#if trigger}
            <Dialog.Trigger class={triggerClass} {@attach ripple}>{@render trigger()}</Dialog.Trigger>
        {/if}
        <Portal>
            <Dialog.Backdrop
                class="fixed inset-0 z-50 bg-gray-950/60 backdrop-blur-sm data-[state=closed]:animate-fade-out data-[state=open]:animate-fade-in"
            />
            <Dialog.Positioner class="fixed inset-0 z-50 flex items-center justify-center p-6">
                <Dialog.Content
                    style="--room: {room}px"
                    class="relative flex max-h-[calc(100dvh-2*max(7rem,var(--room)+1rem))] w-full max-w-lg flex-col gap-6 rounded-card bg-gray-900 py-6 shadow-2xl shadow-black/50 transition-[max-height] duration-500 ease-smooth outline-none data-[state=closed]:animate-pop-out data-[state=open]:animate-pop-in"
                >
                    <Island surface={id} bind:room />
                    <div class="flex flex-col gap-1 px-6">
                        <Dialog.Title class="font-display text-xl font-semibold">{title}</Dialog.Title>
                        {#if description}
                            <Dialog.Description class="text-sm text-gray-400">{description}</Dialog.Description>
                        {/if}
                    </div>
                    <div bind:this={body} class="-my-1 min-h-0 overflow-y-auto px-6 py-1">{@render children()}</div>
                    <OverlayScrollbar viewport={body} />
                    {#if footer}
                        <div class="flex justify-end gap-2 px-6">{@render footer()}</div>
                    {/if}
                </Dialog.Content>
            </Dialog.Positioner>
        </Portal>
    </Dialog.Root>
{/if}
