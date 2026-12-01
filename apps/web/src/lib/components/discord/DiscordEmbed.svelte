<script lang="ts">
    import DiscordComponents from "#lib/components/discord/DiscordComponents.svelte";
    import DiscordDownload from "#lib/components/discord/DiscordDownload.svelte";
    import DiscordMarkdown from "#lib/components/discord/DiscordMarkdown.svelte";
    import DiscordTooltip from "#lib/components/discord/DiscordTooltip.svelte";
    import { getDiscord, getMessageAuthor } from "#lib/discord/context.ts";
    import { calendar } from "#lib/discord/markdown.ts";
    import type { TranscriptEmbed } from "@square/api-client";
    import MaterialSymbolsOpenInBrowserRounded from "~icons/material-symbols/open-in-browser-rounded";
    import MaterialSymbolsPlayArrowRounded from "~icons/material-symbols/play-arrow-rounded";

    let { embed }: { embed: TranscriptEmbed } = $props();

    const discord = getDiscord();
    const author = getMessageAuthor();
    const drawable = $derived(
        !!(
            embed.provider ||
            embed.author ||
            embed.title ||
            embed.description ||
            embed.fields?.length ||
            embed.image ||
            embed.thumbnail ||
            embed.footer
        ),
    );
    const safe = (url: string | undefined) => (url && URL.canParse(url) && /^https?:$/.test(new URL(url).protocol) ? url : undefined);

    function youtubeId(url: string | undefined) {
        if (!url || !URL.canParse(url)) return undefined;
        const link = new URL(url);
        const host = link.hostname.replace(/^(www|m|music)\./, "");
        let id: string | null | undefined;
        if (host === "youtu.be") id = link.pathname.slice(1);
        else if (host === "youtube.com" || host === "youtube-nocookie.com")
            id = link.searchParams.get("v") ?? link.pathname.match(/^\/(?:embed|shorts|live)\/([\w-]+)/)?.[1];
        return id && /^[\w-]{11}$/.test(id) ? id : undefined;
    }

    // Transcripts saved before `video` existed only have the link itself
    const youtube = $derived(youtubeId(embed.video) ?? (embed.thumbnail ? youtubeId(embed.url) : undefined));
    const provider = $derived(embed.provider || (youtube ? "YouTube" : ""));
    let playing = $state(false);
</script>

{#snippet picture(src: string, className: string)}
    <div class={["group/media relative", className]}>
        {#if discord.view}
            <button
                type="button"
                class="block size-full cursor-pointer"
                onclick={() => discord.view?.({ media: [{ src, kind: "image" }], index: 0, author })}
            >
                <img {src} alt="View full size" loading="lazy" class="size-full rounded-sm object-cover" />
            </button>
        {:else}
            <img {src} alt="" loading="lazy" class="size-full rounded-sm object-cover" />
        {/if}
        <DiscordDownload {src} />
    </div>
{/snippet}

{#if embed.components?.length}
    <DiscordComponents components={embed.components} />
{:else if embed.media === "video" && embed.mediaUrl}
    {@const src = embed.mediaUrl}
    <div class="group/media relative w-fit max-w-full">
        {#if discord.view}
            <button
                type="button"
                class="block cursor-pointer"
                onclick={() => discord.view?.({ media: [{ src, kind: "gif", name: "GIF" }], index: 0, author })}
            >
                <video {src} autoplay loop muted playsinline class="max-h-87.5 max-w-[min(550px,100%)] rounded-lg bg-black"></video>
                <span class="sr-only">GIF</span>
            </button>
        {:else}
            <video {src} autoplay loop muted playsinline class="max-h-87.5 max-w-[min(550px,100%)] rounded-lg bg-black"></video>
        {/if}
        <DiscordDownload {src} />
    </div>
{:else if embed.media === "image" && embed.mediaUrl}
    {@render picture(embed.mediaUrl, "max-h-87.5 max-w-[min(550px,100%)]")}
{:else if drawable}
    <div
        style:border-left-color={embed.color || "var(--color-dc-embed)"}
        class={[
            "grid grid-cols-[minmax(0,1fr)_auto] rounded-sm border border-l-4 border-dc-border bg-dc-surface pt-2 pr-4 pb-4 pl-3 text-sm leading-4.5",
            youtube ? "max-w-108" : "max-w-129",
        ]}
    >
        <div class="flex min-w-0 flex-col gap-2 pt-2">
            {#if provider}
                <div class="text-xs leading-4 wrap-anywhere text-dc-muted">{provider}</div>
            {/if}
            {#if embed.author}
                <div class="flex items-center gap-2 font-semibold text-dc-strong">
                    {#if embed.authorIcon}<img src={embed.authorIcon} alt="" loading="lazy" class="size-6 rounded-full" />{/if}
                    <span class="min-w-0 wrap-anywhere">{embed.author}</span>
                </div>
            {/if}
            {#if embed.title}
                <div class="text-base leading-5.5 font-semibold wrap-anywhere text-dc-strong">
                    {#if safe(embed.url)}
                        <a href={safe(embed.url)} target="_blank" rel="noopener noreferrer" class="text-dc-link hover:underline">{embed.title}</a>
                    {:else}
                        {embed.title}
                    {/if}
                </div>
            {/if}
            {#if embed.description && !youtube}<DiscordMarkdown text={embed.description} />{/if}
            {#if embed.fields?.length}
                <div class="grid grid-cols-12 gap-2">
                    {#each embed.fields as field, index (index)}
                        <div class={field.inline ? "col-span-12 sm:col-span-4" : "col-span-12"}>
                            <div class="mb-0.5 font-semibold wrap-anywhere text-dc-strong">{field.name}</div>
                            <DiscordMarkdown text={field.value} />
                        </div>
                    {/each}
                </div>
            {/if}
        </div>
        {#if youtube}
            <div class="relative col-span-2 mt-4 aspect-video w-100 max-w-full overflow-hidden rounded-sm bg-black">
                {#if playing}
                    <iframe
                        src="https://www.youtube-nocookie.com/embed/{youtube}?autoplay=1"
                        title={embed.title || "YouTube video"}
                        allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
                        allowfullscreen
                        class="size-full"
                    ></iframe>
                {:else}
                    {#if embed.thumbnail}<img src={embed.thumbnail} alt="" loading="lazy" class="size-full object-cover" />{/if}
                    <div class="absolute top-1/2 left-1/2 flex -translate-1/2 items-center gap-1 rounded-full bg-black/60 p-1.5">
                        <DiscordTooltip content="Play">
                            <button
                                type="button"
                                class="flex size-8 cursor-pointer items-center justify-center text-dc-media-icon hover:text-white [&_svg]:size-7"
                                onclick={() => (playing = true)}
                            >
                                <MaterialSymbolsPlayArrowRounded />
                            </button>
                        </DiscordTooltip>
                        {#if safe(embed.url)}
                            <DiscordTooltip content="Open in Browser">
                                <a
                                    href={safe(embed.url)}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    class="flex size-8 items-center justify-center text-dc-media-icon hover:text-white [&_svg]:size-6"
                                >
                                    <MaterialSymbolsOpenInBrowserRounded />
                                </a>
                            </DiscordTooltip>
                        {/if}
                    </div>
                {/if}
            </div>
        {:else if embed.thumbnail}
            {@render picture(embed.thumbnail, "mt-2 ml-4 size-20")}
        {/if}
        {#if embed.image}
            {@render picture(embed.image, "col-span-2 mt-4 max-h-75 max-w-full justify-self-start")}
        {/if}
        {#if embed.footer || embed.time}
            <div class="col-span-2 mt-2 flex items-center gap-2 text-xs leading-4 font-medium text-dc-muted">
                {#if embed.footerIcon}<img src={embed.footerIcon} alt="" loading="lazy" class="size-5 rounded-full" />{/if}
                <span class="min-w-0 wrap-anywhere">
                    {embed.footer ?? ""}{embed.footer && embed.time ? " • " : ""}{embed.time ? calendar(embed.time) : ""}
                </span>
            </div>
        {/if}
    </div>
{/if}
