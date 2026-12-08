<script lang="ts">
    import EmptyState from "#lib/components/ui/EmptyState.svelte";
    import ScrollRow from "#lib/components/ui/ScrollRow.svelte";
    import * as music from "#lib/music/music.remote.ts";
    import type { CatalogAlbum, CatalogArtist } from "@square/api-client";
    import MaterialSymbolsAlbumRounded from "~icons/material-symbols/album-rounded";
    import MaterialSymbolsGroupsRounded from "~icons/material-symbols/groups-rounded";
    import MaterialSymbolsMusicVideoRounded from "~icons/material-symbols/music-video-rounded";
    import MaterialSymbolsPersonSearchRounded from "~icons/material-symbols/person-search-rounded";
    import MaterialSymbolsTrendingUpRounded from "~icons/material-symbols/trending-up-rounded";
    import { albumPage, artistPage, type BrowsePage, type Sender } from "./browse.svelte.ts";
    import CatalogCard from "./CatalogCard.svelte";
    import CatalogHeader from "./CatalogHeader.svelte";
    import HeadingSkeleton from "./HeadingSkeleton.svelte";
    import Shelf from "./Shelf.svelte";
    import ShelfSkeleton from "./ShelfSkeleton.svelte";
    import SongList from "./SongList.svelte";
    import TrackSkeleton from "./TrackSkeleton.svelte";

    let {
        guild,
        page,
        sender,
        cutLock,
        queueLock,
        onopen,
    }: {
        guild: string;
        page: BrowsePage & { kind: "artist" };
        sender: Sender;
        cutLock: string | null;
        queueLock: string | null;
        onopen: (page: BrowsePage) => void;
    } = $props();

    // An exact name match wins, else YouTube Music's best guess
    function pick(artists: CatalogArtist[], name: string) {
        const wanted = name.toLocaleLowerCase();
        return (artists.find((artist) => artist.name.toLocaleLowerCase() === wanted) ?? artists[0])?.id ?? null;
    }

    const lookup = $derived(page.id ? null : music.catalogSearch({ guild, q: page.title, type: "artists" }));
    const id = $derived(page.id ?? (lookup?.current ? pick(lookup.current.artists, page.title) : null));
    const artistQuery = $derived(id ? music.catalogArtist({ guild, id }) : null);
    const found = $derived(artistQuery?.current);
    const failed = $derived(lookup?.error ?? artistQuery?.error);
    const missing = $derived(!!lookup?.current && !id);

    const meta = $derived.by(() => {
        if (!found) return null;
        return [found.subscribers && `${found.subscribers} subscribers`, found.audience && `${found.audience} monthly audience`].filter(
            (part): part is string => !!part,
        );
    });
</script>

{#snippet albums(list: CatalogAlbum[])}
    <ScrollRow as="ul" class="gap-3 px-2">
        {#each list as album (album.id)}
            <CatalogCard
                title={album.title}
                subtitle={[album.year, album.kind].filter(Boolean).join(" · ")}
                artworkUrl={album.artworkUrl}
                onopen={() => onopen(albumPage(album))}
                play={album.playUrl
                    ? {
                          onplay: () => sender.send(`album:${album.id}`, album.playUrl, true),
                          lock: cutLock,
                          busy: sender.busy(`album:${album.id}`, true),
                      }
                    : undefined}
            />
        {/each}
    </ScrollRow>
{/snippet}

<section aria-labelledby="browse-page-title" class="flex flex-col gap-6">
    <CatalogHeader
        key="artist:{id ?? page.title}"
        eyebrow="Artist"
        title={found?.name ?? page.title}
        artworkUrl={page.artworkUrl}
        banner={found?.bannerUrl}
        round
        meta={missing ? [] : meta}
        description={found?.description}
        playUrl={found?.playUrl}
        {sender}
        {cutLock}
        {queueLock}
    />
    {#if missing}
        <EmptyState icon={MaterialSymbolsPersonSearchRounded} compact title="Artist not found" text="No artist called {page.title} turned up." />
    {:else if failed && !found}
        <EmptyState
            tone="danger"
            compact
            title="Couldn't load this artist"
            text={failed.message ?? "Square didn't answer. Try again in a moment."}
            retry={() => (lookup?.error ? lookup.refresh() : artistQuery?.refresh())}
        />
    {:else if !found}
        <div aria-label="Loading the artist" aria-busy="true" class="flex flex-col gap-6">
            <div class="flex flex-col gap-1">
                <HeadingSkeleton width="w-20" />
                <TrackSkeleton label="Loading their top songs" count={5} end={["time", "add"]} columns />
            </div>
            <ShelfSkeleton width="w-24" />
            <ShelfSkeleton width="w-28" round />
        </div>
    {:else}
        {#if found.songs.length}
            <Shelf id="artist-top" icon={MaterialSymbolsTrendingUpRounded} title="Top songs">
                <SongList songs={found.songs} {sender} {cutLock} {queueLock} columns />
            </Shelf>
        {/if}
        {#if found.albums.length}
            <Shelf id="artist-albums" icon={MaterialSymbolsAlbumRounded} title="Albums" meta={found.albums.length}>
                {@render albums(found.albums)}
            </Shelf>
        {/if}
        {#if found.singles.length}
            <Shelf id="artist-singles" icon={MaterialSymbolsAlbumRounded} title="Singles and EPs" meta={found.singles.length}>
                {@render albums(found.singles)}
            </Shelf>
        {/if}
        {#if found.videos.length}
            <Shelf id="artist-videos" icon={MaterialSymbolsMusicVideoRounded} title="Videos">
                <SongList songs={found.videos} {sender} {cutLock} {queueLock} columns />
            </Shelf>
        {/if}
        {#if found.related.length}
            <Shelf id="artist-related" icon={MaterialSymbolsGroupsRounded} title="Fans also like">
                <ScrollRow as="ul" class="gap-3 px-2">
                    {#each found.related as artist (artist.id)}
                        <CatalogCard
                            title={artist.name}
                            subtitle={artist.subscribers ? `${artist.subscribers} subscribers` : "Artist"}
                            artworkUrl={artist.artworkUrl}
                            round
                            onopen={() => onopen(artistPage(artist))}
                        />
                    {/each}
                </ScrollRow>
            </Shelf>
        {/if}
        {#if !found.songs.length && !found.albums.length && !found.singles.length && !found.videos.length}
            <p class="px-2 text-sm text-gray-400">Nothing to play from {found.name} yet.</p>
        {/if}
    {/if}
</section>
