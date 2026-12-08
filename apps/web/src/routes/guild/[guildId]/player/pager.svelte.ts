import type { RemoteQuery } from "$app/server";

// Scroll margins stop at the player's own scrollers, so a row this far from the end asks for the next page
export const LOAD_AHEAD = 20;

type Options<P, T> = {
    key: () => unknown;
    initial?: number;
    ready?: () => boolean;
    load: (index: number) => RemoteQuery<P>;
    items: (page: NonNullable<P>) => T[];
    total: (page: NonNullable<P>) => number;
    // Rows on hand before any page, and the total until a page says
    head?: () => T[];
    guess?: () => number;
};

export class Pager<P, T> {
    #options: Options<P, T>;

    count = $derived.by(() => {
        void this.#options.key();
        return this.#options.initial ?? 0;
    });
    pages = $derived.by(() => (this.#options.ready?.() === false ? [] : Array.from({ length: this.count }, (_, i) => this.#options.load(i))));
    // Stops at the first page still loading, so rows never land out of order
    landed = $derived.by(() => {
        const waiting = this.pages.findIndex((page) => page.current === undefined);
        return waiting === -1 ? this.pages.length : waiting;
    });
    answers = $derived(this.pages.slice(0, this.landed).map((page) => page.current as P));
    rows = $derived.by(() => [
        ...(this.#options.head?.() ?? []),
        ...this.answers.flatMap((answer) => (answer == null ? [] : this.#options.items(answer))),
    ]);
    failed = $derived(this.pages.find((page) => page.current === undefined && page.error));
    fetching = $derived(!this.failed && this.landed < this.pages.length);
    total = $derived.by(() => {
        const last = this.answers.at(-1);
        return last == null ? (this.#options.guess?.() ?? 0) : this.#options.total(last);
    });
    // An empty page ends it too, so a total that's off can't loop
    more = $derived.by(() => {
        const last = this.answers.at(-1);
        const stalled = this.answers.length > 0 && (last == null || !this.#options.items(last).length);
        return !this.fetching && !this.failed && !stalled && this.rows.length < this.total;
    });
    loadAt = $derived(this.more ? Math.max(0, this.rows.length - LOAD_AHEAD) : -1);

    constructor(options: Options<P, T>) {
        this.#options = options;
    }

    loadMore = () => {
        if (this.more) this.count += 1;
    };
}
