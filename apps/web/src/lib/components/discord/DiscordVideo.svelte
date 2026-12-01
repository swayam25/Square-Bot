<script lang="ts">
    import "@videojs/html/video/player";
    import "@videojs/html/video/neutral-skin";
    import DiscordDownload from "#lib/components/discord/DiscordDownload.svelte";
    import { storyboard } from "#lib/discord/storyboard.ts";
    import type { Attachment } from "svelte/attachments";
    import type { ClassValue } from "svelte/elements";

    let {
        src,
        name,
        width,
        height,
        maxHeight = "350px",
        fill = false,
        class: className,
    }: {
        src: string;
        name?: string;
        width?: number | null;
        height?: number | null;
        maxHeight?: string;
        fill?: boolean;
        class?: ClassValue;
    } = $props();

    let measured = $state<{ width: number; height: number } | null>(null);
    const size = $derived(measured ?? (width && height ? { width, height } : { width: 400, height: 225 }));

    let thumbnails = $state<string | null>(null);
    const stop = new AbortController();

    const prepare: Attachment<HTMLElement> = (box) => {
        const unlisten = () => {
            box.removeEventListener("pointerenter", start);
            box.removeEventListener("focusin", start);
        };
        const start = () => {
            unlisten();
            void storyboard(src, stop.signal).then((board) => {
                if (!board) return;
                if (stop.signal.aborted) board.revoke();
                else {
                    thumbnails = board.track;
                    stop.signal.addEventListener("abort", board.revoke);
                }
            });
        };
        box.addEventListener("pointerenter", start);
        box.addEventListener("focusin", start);
        return unlisten;
    };

    $effect(() => () => stop.abort());

    const measure: Attachment<HTMLVideoElement> = (video) => {
        const read = () => {
            if (video.videoWidth && video.videoHeight) measured = { width: video.videoWidth, height: video.videoHeight };
        };
        read();
        video.addEventListener("loadedmetadata", read);
        return () => video.removeEventListener("loadedmetadata", read);
    };
</script>

<!-- The skin is a size container and can't take its width from the video -->
<div
    class={["group/media relative max-w-full", fill && "size-full", className]}
    style:aspect-ratio={fill ? undefined : `${size.width} / ${size.height}`}
    style:width={fill ? undefined : `min(${size.width}px, calc(${maxHeight} * ${size.width / size.height}))`}
    {@attach prepare}
>
    <video-player class="block size-full">
        <video-neutral-skin
            class={[
                "block size-full [--media-accent-color:var(--color-dc-blurple)] [--media-accent-text-color:white] [--media-border-color:transparent] [--media-font-family:var(--font-sans)] [--media-scale-unit:14px]",
                fill ? "[--media-border-radius:0] [--media-object-fit:cover]" : "[--media-border-radius:var(--radius-lg)]",
            ]}
        >
            <!-- svelte-ignore a11y_media_has_caption -->
            <video {src} preload="metadata" playsinline {@attach measure}>
                {#if thumbnails}<track kind="metadata" label="thumbnails" src={thumbnails} default />{/if}
            </video>
        </video-neutral-skin>
    </video-player>
    <!-- Narrow skins put their own buttons in the top right corner -->
    <DiscordDownload {src} {name} left />
</div>
