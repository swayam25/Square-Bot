<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Island from "#lib/components/site/Island.svelte";
    import Drawer from "#lib/components/ui/Drawer.svelte";
    import { overlays } from "#lib/components/ui/overlays.svelte.ts";
    import Portal from "#lib/components/ui/Portal.svelte";
    import { mobile } from "#lib/media.ts";
    import { Popover } from "@ark-ui/svelte/popover";
    import type { Snippet } from "svelte";
    import type { ClassValue } from "svelte/elements";

    type Placement = "bottom-start" | "bottom-end" | "top-start" | "top-end" | "bottom" | "top" | "left" | "right" | "right-start" | "right-end";

    let {
        open = $bindable(false),
        title,
        trigger,
        triggerClass,
        placement = "bottom-end",
        contentClass = "w-72",
        children,
        disabled = false,
        plain = false,
        finalFocus,
    }: {
        open?: boolean;
        title: string;
        trigger: Snippet;
        triggerClass?: ClassValue;
        placement?: Placement;
        contentClass?: ClassValue;
        children: Snippet;
        disabled?: boolean;
        plain?: boolean;
        finalFocus?: () => HTMLElement | null;
    } = $props();

    const id = $props.id();
    const covers = $derived(open && !mobile.current);
    $effect(() => {
        if (covers) return overlays.hold(id);
    });
</script>

{#if mobile.current}
    <Drawer bind:open {title} {trigger} {triggerClass} {disabled} {plain} {finalFocus} {children} />
{:else}
    <Popover.Root bind:open positioning={{ placement, gutter: 8 }} finalFocusEl={finalFocus}>
        <Popover.Trigger class={triggerClass} {disabled} {@attach ripple}>{@render trigger()}</Popover.Trigger>
        <Portal>
            <Popover.Positioner class="z-60">
                <Popover.Content
                    aria-label={title}
                    class={[
                        "relative isolate origin-(--transform-origin) rounded-3xl bg-gray-800 p-2 shadow-2xl shadow-black/50 outline-none data-[state=closed]:animate-pop-out data-[state=open]:animate-pop-in",
                        contentClass,
                    ]}
                >
                    <Island surface={id} popup />
                    {@render children()}
                </Popover.Content>
            </Popover.Positioner>
        </Portal>
    </Popover.Root>
{/if}
