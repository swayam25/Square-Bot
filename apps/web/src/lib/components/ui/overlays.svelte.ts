import { untrack } from "svelte";

type Held = { surface: string | null };

class Overlays {
    // Not state: an effect's cleanup would read the old list
    #list: Held[] = [];
    #held = $state.raw<Held[]>([]);

    open = $derived(this.#held.length);
    front = $derived(this.#held.at(-1)?.surface ?? null);
    opened = $state(0);
    closedAt = $state(-Infinity);

    cover() {
        untrack(() => this.opened++);
    }

    hold(surface: string | null = null) {
        this.cover();
        const item = { surface };
        this.#held = this.#list = [...this.#list, item];
        return () => {
            this.#held = this.#list = this.#list.filter((other) => other !== item);
            this.closedAt = performance.now();
        };
    }
}

export const overlays = new Overlays();
