<script lang="ts">
    import { ripple } from "#lib/attachments/ripple.ts";
    import Island from "#lib/components/site/Island.svelte";
    import Seo from "#lib/components/site/Seo.svelte";
    import Drawer from "#lib/components/ui/Drawer.svelte";
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import OverlayScrollbar from "#lib/components/ui/OverlayScrollbar.svelte";
    import Tooltip from "#lib/components/ui/Tooltip.svelte";
    import { formatCount } from "#lib/format.ts";
    import { mobile } from "#lib/media.ts";
    import * as music from "#lib/music/music.remote.ts";
    import { FrameClock } from "#lib/reactive/frame-clock.svelte.ts";
    import { toast } from "#lib/toast.svelte.ts";
    import MaterialSymbolsArrowBackRounded from "~icons/material-symbols/arrow-back-rounded";
    import MaterialSymbolsExploreRounded from "~icons/material-symbols/explore-rounded";
    import MaterialSymbolsLyricsRounded from "~icons/material-symbols/lyrics-rounded";
    import MaterialSymbolsQueueMusicRounded from "~icons/material-symbols/queue-music-rounded";
    import MaterialSymbolsSearchRounded from "~icons/material-symbols/search-rounded";
    import type { PageProps } from "./$types";
    import ArtPanel from "./ArtPanel.svelte";
    import { BrowseNav, type BrowsePage } from "./browse.svelte.ts";
    import ControlsBar from "./ControlsBar.svelte";
    import Equalizer from "./Equalizer.svelte";
    import { trackLyrics } from "./lyrics.remote.ts";
    import More from "./More.svelte";
    import { control, cutInLock, locked, type Access, type Tab } from "./player.ts";
    import SearchPanel from "./SearchPanel.svelte";
    import ServerPill from "./ServerPill.svelte";
    import SidePanel from "./SidePanel.svelte";
    import SkipVote from "./SkipVote.svelte";
    import Stop from "./Stop.svelte";
    import UpNext from "./UpNext.svelte";
    import ZenView, { enterFullscreen } from "./ZenView.svelte";

    const LYRICS_WAIT_MS = 1_500;

    let { data }: PageProps = $props();

    const guild = $derived(data.guild.id);
    const playerQuery = $derived(music.livePlayer(guild));
    const queueQuery = $derived(music.liveQueue(guild));
    const statusQuery = music.liveStatus();

    const player = $derived(playerQuery.current);
    const access = $derived<Access>({
        dj: player?.viewer.dj ?? false,
        inChannel: player?.viewer.inChannel ?? false,
        queueLock: player?.viewer.queueLock ?? null,
        me: data.user?.id ?? null,
    });
    const queue = $derived(queueQuery.current);
    const online = $derived(statusQuery.connected && (statusQuery.current ?? false));

    const now = new FrameClock(() => !!player?.track && !player.paused && online);

    const playhead = $derived.by(() => {
        if (!player?.track) return 0;
        const elapsed = player.paused || !online ? 0 : Math.max(0, now.current - player.positionAt);
        const at = player.positionMs + elapsed;
        return player.track.isStream ? at : Math.min(at, player.track.lengthMs);
    });

    // The released spot is held until the bot's next push, so nothing flicks back to the old one meanwhile
    let seeking = $state<number | null>(null);
    let held = $state<{ ms: number; since: number } | null>(null);
    const heldMs = $derived(held && player?.positionAt === held.since ? held.ms : null);
    const position = $derived(player?.track && seeking !== null ? seeking * player.track.lengthMs : (heldMs ?? playhead));

    async function seek(ms: number) {
        if (!player) return;
        const since = player.positionAt;
        const target = { ms, since };
        held = target;
        const ok = await control(music.seekTrack({ guild, positionMs: ms }));
        setTimeout(() => held === target && (held = null), ok ? 1500 : 0);
    }

    let heard: { guild: string; at: number | null } | null = null;
    $effect(() => {
        if (!player) return;
        const failure = player.failure;
        const at = failure?.at ?? null;
        if (failure && heard?.guild === guild && heard.at !== at) {
            toast.error(`Couldn't play ${failure.title}`, {
                description: failure.reason ?? "The music server couldn't load it. Try another song or source.",
            });
        }
        heard = { guild, at };
    });

    const track = $derived(player?.track ?? null);
    const lyricsQuery = $derived(
        track && !track.isStream ? trackLyrics({ title: track.title, artist: track.author, durationMs: track.lengthMs }) : null,
    );
    const lyricsOff = $derived.by(() => {
        if (!track) return "Lyrics show up while a song plays";
        if (track.isStream) return "Live streams don't have lyrics";
        const found = lyricsQuery?.current;
        if (found === null) return "No lyrics for this song";
        if (found?.instrumental) return "Instrumental, nothing to sing along to";
        return false;
    });

    // Picked once per server, then only by the user. Plain state because a writable $derived re-ran on track changes
    let picked = $state<{ guild: string; tab: Tab } | null>(null);
    let waitingForLyrics = $state(true);
    $effect(() => {
        void guild;
        waitingForLyrics = true;
        const timer = setTimeout(() => (waitingForLyrics = false), LYRICS_WAIT_MS);
        return () => clearTimeout(timer);
    });
    $effect(() => {
        if (picked?.guild === guild || !player || !queue) return;
        if (player.track && lyricsQuery && !lyricsQuery.ready && !lyricsQuery.error && waitingForLyrics) return;
        const hasLyrics = lyricsQuery?.ready && !lyricsOff;
        picked = { guild, tab: player.track && hasLyrics ? "lyrics" : "browse" };
    });
    const tab = $derived(picked?.guild === guild ? picked.tab : "browse");
    const setTab = (next: Tab) => (picked = { guild, tab: next });
    let sheet = $state(false);
    let searching = $state(false);
    const TAB_TITLES: Record<Tab, string> = { queue: "Up next", browse: "Browse", history: "History", lyrics: "Lyrics" };
    function openSheet(next: Tab) {
        setTab(next);
        sheet = true;
    }

    const browse = new BrowseNav();
    $effect(() => {
        void guild;
        browse.home();
    });
    // A deliberate click on an artist, album or playlist, so this is the one place the tab changes for the member
    function openPage(page: BrowsePage) {
        browse.open(page);
        if (mobile.current) {
            searching = false;
            openSheet("browse");
        } else setTab("browse");
    }

    const hasTrack = $derived(!!track);
    let zen = $derived.by(() => (void hasTrack, false));
    function openZen() {
        enterFullscreen();
        zen = true;
    }

    let scroller = $state<HTMLElement | null>(null);
    const lock = $derived(locked(access));
    const idle = $derived(lock ?? (track ? null : "Nothing is playing"));
    const playLock = $derived(access.queueLock ?? (player ? cutInLock(player, access) : null));
    const server = $derived({
        name: data.guild.name,
        iconUrl: data.guild.iconUrl,
        href: data.guild.canManage ? `/guild/${guild}/music` : `/guild/${guild}`,
    });
</script>

<Seo title="Player · {data.guild.name}" description="Control the music in {data.guild.name} live." />

{#snippet home()}
    <Tooltip content="Back to {server.name}">
        <a
            href={server.href}
            aria-label="Back to {server.name}"
            class="ripple flex size-10 shrink-0 items-center justify-center rounded-2xl bg-white/10 backdrop-blur-xl transition-colors hover:bg-white/15"
            {@attach ripple}
        >
            <MaterialSymbolsArrowBackRounded class="size-5" />
        </a>
    </Tooltip>
{/snippet}

{#snippet dockButton(label: string, Icon: typeof MaterialSymbolsSearchRounded, onclick: () => void, off: string | false = false, count?: number)}
    <Tooltip content={off || null} class="w-full">
        <!-- The badge sits beside the button, which clips anything outside it for the ripple -->
        <span class="relative flex w-full">
            <button
                type="button"
                aria-haspopup="dialog"
                disabled={!!off}
                class="ripple flex h-14 w-full flex-col items-center justify-center gap-0.5 rounded-control-lg text-2xs font-medium text-gray-400 transition-colors hover:bg-white/5 hover:text-gray-100 disabled:opacity-40 [&_svg]:size-6"
                {@attach ripple}
                {onclick}
            >
                <Icon />{label}
            </button>
            {#if count}
                <span
                    aria-hidden="true"
                    class="pointer-events-none absolute top-1 right-2 rounded-md bg-accent px-1.5 font-mono text-2xs leading-4 font-semibold text-cyan-950"
                >
                    {formatCount(count)}
                </span>
            {/if}
        </span>
    </Tooltip>
{/snippet}

<div class="relative flex h-dvh overflow-hidden bg-gray-950">
    <div class="relative isolate flex min-h-0 min-w-0 flex-1 animate-shell-in flex-col overflow-clip bg-gray-950">
        {#if track?.artworkUrl}
            <img
                src={track.artworkUrl}
                alt=""
                aria-hidden="true"
                referrerpolicy="no-referrer"
                class="pointer-events-none absolute inset-0 -z-10 size-full scale-125 object-cover opacity-30 blur-3xl"
            />
            <span aria-hidden="true" class="pointer-events-none absolute inset-0 -z-10 bg-linear-to-b from-gray-950/10 to-gray-950/80"></span>
        {/if}

        {#if player && mobile.current}
            <main class="flex size-full flex-col gap-4 overflow-hidden p-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
                <header class="flex shrink-0 items-center gap-2">
                    {@render home()}
                    <ServerPill {guild} name={server.name} iconUrl={server.iconUrl} {player} {online} class="ml-auto" />
                </header>
                <ArtPanel {player} compact />
                {#if player.vote}<SkipVote {guild} {player} vote={player.vote} {access} />{/if}
                <ControlsBar {guild} {player} {position} {access} queued={queue?.total ?? 0} bind:seeking onseek={seek} compact onzen={openZen} />
                <UpNext {queue} onclick={() => openSheet("queue")} />
                <nav aria-label="Player" class="grid shrink-0 grid-cols-6 gap-1 rounded-3xl bg-gray-900/80 p-1 backdrop-blur-xl">
                    {@render dockButton("Search", MaterialSymbolsSearchRounded, () => (searching = true))}
                    {@render dockButton("Browse", MaterialSymbolsExploreRounded, () => openSheet("browse"))}
                    {@render dockButton("Lyrics", MaterialSymbolsLyricsRounded, () => openSheet("lyrics"), lyricsOff)}
                    {@render dockButton("Up next", MaterialSymbolsQueueMusicRounded, () => openSheet("queue"), false, queue?.total)}
                    <Equalizer {guild} {player} lock={idle} dock />
                    <More
                        {guild}
                        {player}
                        {lock}
                        {idle}
                        onhistory={() => openSheet("history")}
                        onzen={openZen}
                        triggerClass="ripple flex h-14 w-full flex-col items-center justify-center gap-0.5 rounded-control-lg text-2xs font-medium text-gray-400 transition-colors hover:bg-white/5 hover:text-gray-100 [&_svg]:size-6"
                    />
                </nav>
            </main>
            <Drawer bind:open={sheet} title={TAB_TITLES[tab]} plain class="h-[calc(100dvh-4rem)]">
                <SidePanel {guild} {player} {queue} {position} {online} {lyricsOff} {access} bind:tab={() => tab, setTab} nav={browse} sheet />
            </Drawer>
            <Drawer bind:open={searching} title="Search" plain class="h-[calc(100dvh-4rem)]">
                <SearchPanel {guild} lock={access.queueLock} {playLock} onopen={openPage} sheet />
            </Drawer>
        {:else if player}
            <header
                class="relative z-30 flex h-18 shrink-0 items-center gap-4 px-6 pt-4 lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,34rem)_minmax(0,1fr)] xl:grid-cols-[minmax(0,1fr)_minmax(0,44rem)_minmax(0,1fr)]"
            >
                <div class="flex min-w-0 items-center gap-4">{@render home()}</div>
                <SearchPanel {guild} lock={access.queueLock} {playLock} onopen={openPage} class="min-w-0 flex-1" />
                <div class="flex min-w-0 items-center justify-end gap-2">
                    <ServerPill {guild} name={server.name} iconUrl={server.iconUrl} {player} {online} />
                    {#if track}<Stop {guild} {lock} />{/if}
                </div>
            </header>
            <main
                bind:this={scroller}
                class="flex min-h-0 flex-1 flex-col gap-6 overflow-y-auto overscroll-contain px-6 pt-4 pb-6 lg:grid lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] lg:gap-8 lg:overflow-hidden"
            >
                <div class="flex shrink-0 flex-col items-center justify-center gap-6 lg:min-h-0 lg:shrink">
                    <ArtPanel {player} />
                    <ControlsBar {guild} {player} {position} {access} queued={queue?.total ?? 0} bind:seeking onseek={seek} onzen={openZen} />
                    {#if player.vote}<SkipVote {guild} {player} vote={player.vote} {access} />{/if}
                </div>
                <SidePanel {guild} {player} {queue} {position} {online} {lyricsOff} {access} bind:tab={() => tab, setTab} nav={browse} />
            </main>
        {:else if playerQuery.error}
            <main class="flex size-full p-2">
                <EmptyState
                    tone="danger"
                    card
                    class="flex-1"
                    title="Couldn't load the player"
                    text={playerQuery.error.message ?? "Square didn't answer. Try again in a moment."}
                    retry={() => playerQuery.reconnect()}
                />
            </main>
        {:else}
            <main aria-hidden="true" class="flex size-full flex-col gap-6 p-4 md:p-6">
                <div class="h-10 w-full shrink-0 skeleton rounded-2xl"></div>
                <div class="grid min-h-0 flex-1 gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
                    <div class="h-full skeleton rounded-card"></div>
                    <div class="hidden skeleton rounded-card lg:block"></div>
                </div>
            </main>
        {/if}
        <OverlayScrollbar viewport={scroller} inset={24} />
    </div>
    <!-- Outside the isolated frame, whose stacking context would keep it under dialogs -->
    <Island docked={!mobile.current} />
</div>

{#if player?.track}
    <ZenView bind:open={zen} {guild} track={player.track} {position} playing={!player.paused && online} {lyricsOff} lock={locked(access)} />
{/if}
