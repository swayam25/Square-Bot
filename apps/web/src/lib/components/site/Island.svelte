<script lang="ts">
    import Avatar from "#lib/components/ui/Avatar.svelte";
    import { overlays } from "#lib/components/ui/overlays.svelte.ts";
    import { mobile } from "#lib/media.ts";
    import { type Toast, toasts, type Tone } from "#lib/toast.svelte.ts";
    import type { Component } from "svelte";
    import { blur } from "svelte/transition";
    import MaterialSymbolsCheckCircleRounded from "~icons/material-symbols/check-circle-rounded";
    import MaterialSymbolsErrorRounded from "~icons/material-symbols/error-rounded";
    import MaterialSymbolsInfoRounded from "~icons/material-symbols/info-rounded";
    import MaterialSymbolsWarningRounded from "~icons/material-symbols/warning-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";

    let {
        docked = false,
        surface = null,
        popup = false,
        room = $bindable(0),
    }: { docked?: boolean; surface?: string | null; popup?: boolean; room?: number } = $props();

    const tones: Record<Tone, { icon: Component; class: string }> = {
        success: { icon: MaterialSymbolsCheckCircleRounded, class: "bg-emerald-400/10 text-emerald-400" },
        info: { icon: MaterialSymbolsInfoRounded, class: "bg-accent/10 text-accent" },
        warning: { icon: MaterialSymbolsWarningRounded, class: "bg-amber-400/10 text-amber-400" },
        error: { icon: MaterialSymbolsErrorRounded, class: "bg-red-400/10 text-red-400" },
        loading: { icon: SvgSpinners90RingWithBg, class: "bg-gray-800 text-gray-400" },
    };

    const current = $derived(overlays.front === surface ? toasts.current : null);
    const place = $derived(docked && overlays.open === 0);

    let held = $state<Toast | null>(null);
    let left = $state(false);
    $effect(() => {
        if (!current) return;
        held = current;
        left = place;
    });
    const item = $derived(current ?? held);
    const open = $derived(current !== null);
    const framed = $derived(open ? place : left);

    let root = $state<HTMLElement>();
    let track = $state(0);
    let width = $state(0);
    let height = $state(0);

    const ledge = $derived(surface !== null && !popup);
    const centered = $derived(ledge || mobile.current);
    const below = $derived(popup && !!item && !!root && root.parentElement!.getBoundingClientRect().top < height);

    $effect(() => {
        room = open ? height : 0;
    });

    const shape = $derived(below ? "rounded-b-3xl" : centered || popup ? "rounded-t-3xl" : "rounded-tl-3xl");

    const motion = $derived(
        open
            ? "width 550ms var(--ease-spring), height 650ms var(--ease-spring)"
            : "width 350ms var(--ease-smooth) 80ms, height 300ms var(--ease-smooth) 80ms",
    );
</script>

<div
    bind:this={root}
    bind:clientWidth={track}
    class={[
        "pointer-events-none flex",
        centered || popup ? "justify-center" : "justify-end",
        popup
            ? ["absolute inset-x-0 -z-1", below ? "top-[calc(100%-1.5rem)]" : "bottom-[calc(100%-1.5rem)]"]
            : ledge
              ? "absolute inset-x-15 bottom-[calc(100%-1px)]"
              : ["bottom-0 z-110", framed ? "absolute" : "fixed", mobile.current ? "inset-x-12" : "right-0"],
    ]}
>
    <div
        role="status"
        aria-live="polite"
        inert={!open}
        style:width="{popup ? track : open ? width : 0}px"
        style:height="{open ? height + (popup ? 24 : 0) : 0}px"
        style:transition={motion}
        style:--fillet={open ? "1.5rem" : "0px"}
        class={[
            "relative shrink-0",
            popup ? "bg-gray-800" : "bg-gray-900",
            shape,
            !framed && !surface && "drop-shadow-[0_0_1rem] drop-shadow-black/60",
            open && "pointer-events-auto",
        ]}
    >
        {#if !popup}
            {#if centered}
                <span aria-hidden="true" class="fillet fillet-flip absolute bottom-0 left-full" style:transition={motion}></span>
            {:else}
                <span aria-hidden="true" class="fillet absolute right-0 bottom-full" style:transition={motion}></span>
            {/if}
            <span aria-hidden="true" class="fillet absolute right-full bottom-0" style:transition={motion}></span>
        {/if}

        <div class={["absolute inset-0 overflow-hidden", shape]}>
            <div
                bind:clientWidth={width}
                bind:clientHeight={height}
                style:width={popup || (mobile.current && !ledge) ? `${track}px` : undefined}
                style:max-width={ledge ? `min(22rem, ${track}px)` : undefined}
                class={[
                    "absolute transition-[opacity,scale,filter]",
                    popup ? (below ? "top-6 origin-top" : "bottom-6 origin-bottom") : "bottom-0",
                    !framed && !surface && "pb-[env(safe-area-inset-bottom)]",
                    centered || popup ? "left-1/2 w-max -translate-x-1/2" : "right-0 w-max max-w-88 origin-bottom-right",
                    centered && !popup && "origin-bottom",
                    open ? "scale-100 opacity-100 blur-[0px] delay-150 duration-300" : "scale-95 opacity-0 blur-sm duration-150",
                ]}
            >
                {#if item}
                    {@const tone = tones[item.tone]}
                    {#key item.id}
                        <button
                            type="button"
                            aria-label={item.tone === "loading" ? undefined : `Dismiss: ${item.message}`}
                            disabled={item.tone === "loading"}
                            class="flex w-full items-center gap-4 p-4 pr-6 text-left disabled:cursor-default"
                            onclick={() => toasts.dismiss(item.id)}
                            in:blur={{ amount: 6, duration: 300, delay: 100 }}
                        >
                            {#if item.person}
                                <Avatar src={item.person.avatarUrl} name={item.person.name} class="size-10" />
                            {:else}
                                <span class={["flex size-10 shrink-0 items-center justify-center rounded-2xl", tone.class]}>
                                    <tone.icon class="size-5" />
                                </span>
                            {/if}
                            <span class="flex min-w-0 flex-col">
                                <span class="line-clamp-4 text-sm font-semibold wrap-break-word">{item.message}</span>
                                {#if item.description}
                                    <span class="line-clamp-4 text-xs wrap-break-word text-gray-400">
                                        {#if typeof item.description === "string"}{item.description}{:else}{@render item.description()}{/if}
                                    </span>
                                {/if}
                            </span>
                        </button>
                    {/key}
                {/if}
            </div>
        </div>
    </div>
</div>

<style>
    .fillet {
        width: var(--fillet);
        height: var(--fillet);
        background: radial-gradient(circle farthest-side at 0 0, transparent 98%, var(--color-gray-900) 100%);
    }

    .fillet-flip {
        background: radial-gradient(circle farthest-side at 100% 0, transparent 98%, var(--color-gray-900) 100%);
    }
</style>
