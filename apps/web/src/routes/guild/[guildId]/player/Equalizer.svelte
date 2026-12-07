<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Button from "#lib/components/ui/Button.svelte";
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import Popup from "#lib/components/ui/Popup.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { mobile } from "#lib/media.ts";
    import { barsAt } from "#lib/music/bars.ts";
    import * as music from "#lib/music/music.remote.ts";
    import type { EqPreset, PlayerState } from "@square/api-client";
    import MaterialSymbolsEqualizerRounded from "~icons/material-symbols/equalizer-rounded";
    import MaterialSymbolsReplayRounded from "~icons/material-symbols/replay-rounded";
    import SvgSpinners90RingWithBg from "~icons/svg-spinners/90-ring-with-bg";
    import { control } from "./player.ts";

    let { guild, player, lock = null, dock = false }: { guild: string; player: PlayerState; lock?: string | null; dock?: boolean } = $props();

    const presetsQuery = $derived(music.eqPresets(guild));
    const presets = $derived(presetsQuery.current);

    const SLOT_TITLES: Record<string, string> = { equalizer: "Tone", timescale: "Speed and pitch" };
    type Group = { title: string; hint: string; presets: EqPreset[] };
    const groups = $derived.by(() => {
        const slots: Record<string, EqPreset[]> = {};
        for (const preset of presets ?? []) (slots[preset.slot] ??= []).push(preset);
        const shared: Group[] = [];
        const free: EqPreset[] = [];
        for (const [slot, list] of Object.entries(slots)) {
            if (list.length > 1) shared.push({ title: SLOT_TITLES[slot] ?? slot, hint: "One at a time", presets: list });
            else free.push(...list);
        }
        return free.length ? [...shared, { title: "Effects", hint: "Mix any", presets: free }] : shared;
    });

    const active = $derived(presets?.filter((preset) => player.eq.includes(preset.name)).map((preset) => preset.label) ?? []);
    const on = $derived(player.eq.length > 0);
    const summary = $derived(active.length === 1 ? active[0] : active.length ? `${active.length} filters` : "Filters");

    let busy = $state<string | null>(null);
    async function run(key: string, action: ReturnType<typeof music.resetEq>) {
        if (busy) return;
        busy = key;
        await control(action);
        busy = null;
    }
    const RESET = "reset";
</script>

<Tooltip content={lock}>
    <Popup
        title="Filters"
        placement="top-start"
        contentClass="w-[28rem]"
        disabled={!!lock}
        triggerClass={dock
            ? [
                  "ripple flex h-14 w-full flex-col items-center justify-center gap-0.5 rounded-control-lg text-2xs font-medium transition-colors disabled:opacity-40 [&_svg]:size-6",
                  on ? "bg-violet-500/20 text-violet-300" : "text-gray-400 hover:bg-white/5 hover:text-gray-100",
              ]
            : [
                  "ripple flex h-10 max-w-48 items-center gap-2 rounded-2xl px-3 text-sm font-medium transition-colors disabled:opacity-40 [&_svg]:size-5",
                  on ? "bg-violet-500/20 text-violet-300 hover:bg-violet-500/30" : "bg-white/10 hover:bg-white/15",
              ]}
    >
        {#snippet trigger()}
            <MaterialSymbolsEqualizerRounded class="shrink-0" /><span class="truncate">{dock ? "Filters" : summary}</span>
        {/snippet}

        <div class="flex flex-col gap-4 md:p-2">
            <div class="flex h-10 items-center gap-2 max-md:hidden">
                <h2 class="font-display text-lg font-semibold">Filters</h2>
                <span class="text-xs text-gray-400">Everyone hears them</span>
                <Tooltip content={lock ?? (on ? null : "Nothing is turned on")} class="ml-auto">
                    <Button
                        variant="ghost"
                        loading={busy === RESET}
                        disabled={!!lock || !on || (busy !== null && busy !== RESET)}
                        onclick={() => run(RESET, music.resetEq({ guild }))}
                    >
                        {#if busy !== RESET}<MaterialSymbolsReplayRounded />{/if}Reset
                    </Button>
                </Tooltip>
            </div>
            {#if mobile.current}<p class="-mt-2 text-sm text-gray-400">Everyone in the voice channel hears them.</p>{/if}

            {#if presets}
                {#each groups as group (group.title)}
                    <section class="flex flex-col gap-2">
                        <h3 class="flex items-baseline justify-between gap-4 px-1 text-xs font-medium text-gray-400">
                            {group.title}<span class="font-normal">{group.hint}</span>
                        </h3>
                        <div class="grid grid-cols-3 gap-2">
                            {#each group.presets as preset (preset.name)}
                                {@const pressed = player.eq.includes(preset.name)}
                                <Tooltip content={lock ?? preset.description} class="w-full">
                                    <button
                                        type="button"
                                        aria-pressed={pressed}
                                        aria-busy={busy === preset.name}
                                        disabled={!!lock || (busy !== null && busy !== preset.name)}
                                        class={[
                                            "ripple flex h-16 w-full flex-col items-start justify-between rounded-2xl px-3 py-2.5 text-left transition-colors disabled:opacity-50",
                                            pressed
                                                ? "bg-violet-500/20 text-violet-300 hover:bg-violet-500/30"
                                                : "bg-white/5 text-gray-100 hover:bg-white/10",
                                        ]}
                                        {@attach ripple}
                                        onclick={() => run(preset.name, music.setEq({ guild, preset: preset.name, enabled: !pressed }))}
                                    >
                                        {#if busy === preset.name}
                                            <SvgSpinners90RingWithBg class="size-3.5" />
                                        {:else}
                                            <span aria-hidden="true" class="flex h-3.5 items-end gap-0.5 opacity-70">
                                                {#each barsAt(preset.name, 5) as height, i (i)}
                                                    <span class="w-0.75 rounded-full bg-current" style:height="{Math.max(25, height * 100)}%"></span>
                                                {/each}
                                            </span>
                                        {/if}
                                        <span class="w-full truncate text-sm font-semibold">{preset.label}</span>
                                    </button>
                                </Tooltip>
                            {/each}
                        </div>
                    </section>
                {/each}
            {:else if presetsQuery.error}
                <EmptyState
                    tone="danger"
                    compact
                    title="Couldn't load the filters"
                    text={presetsQuery.error.message ?? "Square didn't answer. Try again in a moment."}
                    retry={() => presetsQuery.refresh()}
                />
            {:else}
                <div aria-hidden="true" class="grid grid-cols-3 gap-2">
                    {#each Array.from({ length: 9 }, (_, i) => i) as i (i)}
                        <span class="h-16 skeleton rounded-2xl"></span>
                    {/each}
                </div>
            {/if}

            {#if mobile.current}
                <Tooltip content={lock ?? (on ? null : "Nothing is turned on")} class="w-full">
                    <Button
                        variant="ghost"
                        loading={busy === RESET}
                        disabled={!!lock || !on || (busy !== null && busy !== RESET)}
                        class="w-full"
                        onclick={() => run(RESET, music.resetEq({ guild }))}
                    >
                        {#if busy !== RESET}<MaterialSymbolsReplayRounded />{/if}Reset
                    </Button>
                </Tooltip>
            {/if}
        </div>
    </Popup>
</Tooltip>
