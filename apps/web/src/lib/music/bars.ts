// NOTE: decorative, not the song's real loudness. `imaging/bars.py` in the bot ports this line for line, so keep both identical
const SAMPLES = 96;
const FADE = 0.04;

function hash(text: string) {
    let h = 0x811c9dc5;
    for (let i = 0; i < text.length; i++) {
        h ^= text.charCodeAt(i);
        h = Math.imul(h, 0x01000193);
    }
    return h >>> 0;
}

function random(seed: number) {
    let a = seed;
    return () => {
        a = (a + 0x6d2b79f5) | 0;
        let t = Math.imul(a ^ (a >>> 15), 1 | a);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}

function shape(seed: string) {
    const rand = random(hash(seed));
    const waves = Array.from({ length: 3 }, () => ({ freq: 1 + rand() * 5, phase: rand() * 2 * Math.PI, weight: 0.3 + rand() * 0.7 }));
    const total = waves.reduce((sum, wave) => sum + wave.weight, 0);
    return Array.from({ length: SAMPLES }, (_, i) => {
        const t = i / (SAMPLES - 1);
        const body = waves.reduce((sum, wave) => sum + wave.weight * Math.sin(2 * Math.PI * wave.freq * t + wave.phase), 0) / total;
        const fade = Math.min(1, t / FADE, (1 - t) / FADE);
        return fade * (0.15 + 0.45 * ((body + 1) / 2) + 0.4 * rand());
    });
}

export function barsAt(seed: string, count: number) {
    const samples = shape(seed);
    return Array.from({ length: count }, (_, i) => {
        const at = (count > 1 ? i / (count - 1) : 0) * (SAMPLES - 1);
        const low = Math.floor(at);
        const high = Math.min(low + 1, SAMPLES - 1);
        return samples[low] + (samples[high] - samples[low]) * (at - low);
    });
}
