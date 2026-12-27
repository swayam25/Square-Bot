import { fileURLToPath } from "node:url";
import adapter from "@sveltejs/adapter-node";
import { sveltekit } from "@sveltejs/kit/vite";
import tailwindcss from "@tailwindcss/vite";
import Icons from "unplugin-icons/vite";
import { defineConfig, type Plugin } from "vite";

// Twemoji leads every font stack, so these would turn digits, © and ™ into emoji. Keep in sync with the bot's `fonts._TEXT_FIRST`
const TEXT_FIRST = [[0x00, 0xff], [0x203c], [0x2049], [0x2122], [0x2139], [0x2194, 0x2199], [0x21a9, 0x21aa]].map(([a, b = a]) => [a, b] as const);

const TWEMOJI_CSS = fileURLToPath(import.meta.resolve("@emoji-components/twemoji-font/twemoji.css"));

function withoutTextFirst(range: string, fail: (message: string) => never) {
    const kept: [number, number][] = [];
    for (const token of range.split(",").map((part) => part.trim())) {
        const match = /^U\+([0-9A-F]+)(?:-([0-9A-F]+))?$/i.exec(token);
        if (!match) fail(`Unexpected unicode-range token in the Twemoji CSS: ${token}`);
        const [start, end] = [parseInt(match[1], 16), parseInt(match[2] ?? match[1], 16)];
        let from = start;
        for (const [a, b] of TEXT_FIRST) {
            if (b < from || a > end) continue;
            if (a > from) kept.push([from, a - 1]);
            from = b + 1;
        }
        if (from <= end) kept.push([from, end]);
    }
    return kept.map(([a, b]) => (a === b ? `U+${a.toString(16)}` : `U+${a.toString(16)}-${b.toString(16)}`)).join(", ");
}

function twemoji(): Plugin {
    const done = new Set<string>();
    let building = false;
    return {
        name: "square-twemoji",
        enforce: "pre",
        configResolved(config) {
            building = config.command === "build";
        },
        transform: {
            filter: { id: new RegExp(`^${TWEMOJI_CSS.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(\\?.*)?$`) },
            handler(code) {
                const fail: (message: string) => never = (message) => this.error(message);
                const faces = code.match(/@font-face\s*{[^}]*}/g);
                if (!faces) fail("No @font-face rules in the Twemoji CSS");
                const text = faces.flatMap((face) => {
                    const range = withoutTextFirst(/unicode-range:([^;]+);/.exec(face)?.[1] ?? fail(`No unicode-range in ${face}`), fail);
                    return range ? [face.replace(/unicode-range:[^;]+;/, `unicode-range: ${range};`)] : [];
                });
                const full = faces.map((face) =>
                    face.replace(/font-family:[^;]+;/, 'font-family: "Twemoji Full";').replace(/font-display:[^;]+;/, "font-display: block;"),
                );
                done.add(this.environment.name);
                return { code: [...text, ...full].join("\n"), map: null };
            },
        },
        buildEnd(error) {
            if (building && !error && !done.has(this.environment.name)) this.error(`${TWEMOJI_CSS} was never transformed`);
        },
    };
}

export default defineConfig({
    envDir: "../..",
    plugins: [
        twemoji(),
        tailwindcss(),
        Icons({ compiler: "svelte" }),
        sveltekit({
            compilerOptions: {
                // Force runes mode for the project, except for libraries. Can be removed in svelte 6.
                runes: ({ filename }) => (filename.split(/[/\\]/).includes("node_modules") ? undefined : true),
            },
            adapter: adapter(),
            csp: {
                mode: "auto",
                directives: {
                    "default-src": ["self"],
                    "script-src": ["self"],
                    // Svelte transitions and `style:` directives write inline styles
                    "style-src": ["self", "unsafe-inline"],
                    // Covers and avatars come from Discord and every music service's CDN
                    "img-src": ["self", "data:", "blob:", "https:"],
                    // Transcript videos come from Discord's CDN, GIF embeds from hosts like Tenor, and composer uploads preview as blobs
                    "media-src": ["self", "blob:", "https:"],
                    "font-src": ["self", "data:"],
                    "connect-src": ["self"],
                    "frame-src": ["https://www.youtube-nocookie.com"],
                    "frame-ancestors": ["none"],
                    "form-action": ["self"],
                    "base-uri": ["self"],
                    "object-src": ["none"],
                },
            },
            experimental: { remoteFunctions: true },
        }),
    ],
});
