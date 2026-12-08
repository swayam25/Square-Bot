export const SEARCH_KINDS = ["all", "songs", "videos", "albums", "artists", "playlists"] as const;
export type SearchKind = (typeof SEARCH_KINDS)[number];

// YouTube Music's code for the worldwide charts
export const GLOBAL_REGION = "ZZ";

const REGION_NAMES = new Intl.DisplayNames(["en"], { type: "region" });

export function regionName(code: string) {
    return code === GLOBAL_REGION ? "Global" : (REGION_NAMES.of(code) ?? code);
}

export function regionFlag(code: string) {
    if (code === GLOBAL_REGION) return "🌐";
    return String.fromCodePoint(...[...code].map((letter) => 0x1f1e6 + letter.charCodeAt(0) - 65));
}
