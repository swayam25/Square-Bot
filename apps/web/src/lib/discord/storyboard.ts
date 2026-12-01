const COLUMNS = 10;
const FRAME_WIDTH = 160;
const MAX_FRAMES = 60;

function once(target: HTMLVideoElement, event: string, signal: AbortSignal) {
    return new Promise<void>((resolve, reject) => {
        const done = () => {
            target.removeEventListener(event, ok);
            target.removeEventListener("error", fail);
            signal.removeEventListener("abort", fail);
        };
        const ok = () => {
            done();
            resolve();
        };
        const fail = () => {
            done();
            reject(new Error(`No ${event}`));
        };
        target.addEventListener(event, ok);
        target.addEventListener("error", fail);
        signal.addEventListener("abort", fail);
    });
}

function stamp(seconds: number) {
    const ms = Math.round(seconds * 1000);
    const pad = (value: number, size = 2) => String(value).padStart(size, "0");
    return `${pad(Math.floor(ms / 3_600_000))}:${pad(Math.floor(ms / 60_000) % 60)}:${pad(Math.floor(ms / 1000) % 60)}.${pad(ms % 1000, 3)}`;
}

// Streams the file a second time. Null when a cross-origin file without CORS taints the canvas
export async function storyboard(src: string, signal: AbortSignal): Promise<{ track: string; revoke: () => void } | null> {
    const video = document.createElement("video");
    video.crossOrigin = "anonymous";
    video.muted = true;
    video.preload = "auto";
    video.src = src;
    const urls: string[] = [];
    try {
        await once(video, "loadedmetadata", signal);
        const { duration, videoWidth, videoHeight } = video;
        if (!Number.isFinite(duration) || !duration || !videoWidth || !videoHeight) return null;
        const count = Math.min(MAX_FRAMES, Math.max(1, Math.floor(duration)));
        const step = duration / count;
        const height = Math.round((FRAME_WIDTH * videoHeight) / videoWidth);
        const canvas = document.createElement("canvas");
        canvas.width = FRAME_WIDTH * Math.min(COLUMNS, count);
        canvas.height = height * Math.ceil(count / COLUMNS);
        const context = canvas.getContext("2d");
        if (!context) return null;
        const at = (index: number) => [(index % COLUMNS) * FRAME_WIDTH, Math.floor(index / COLUMNS) * height] as const;
        for (let index = 0; index < count; index++) {
            video.currentTime = Math.min(duration - 0.05, (index + 0.5) * step);
            await once(video, "seeked", signal);
            context.drawImage(video, ...at(index), FRAME_WIDTH, height);
        }
        const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.75));
        if (!blob || signal.aborted) return null;
        const image = URL.createObjectURL(blob);
        urls.push(image);
        let vtt = "WEBVTT\n";
        for (let index = 0; index < count; index++) {
            const [x, y] = at(index);
            vtt += `\n${stamp(index * step)} --> ${stamp(Math.min(duration, (index + 1) * step))}\n${image}#xywh=${x},${y},${FRAME_WIDTH},${height}\n`;
        }
        const track = URL.createObjectURL(new Blob([vtt], { type: "text/vtt" }));
        urls.push(track);
        return { track, revoke: () => urls.forEach((url) => URL.revokeObjectURL(url)) };
    } catch {
        urls.forEach((url) => URL.revokeObjectURL(url));
        return null;
    } finally {
        video.removeAttribute("src");
        video.load();
    }
}
