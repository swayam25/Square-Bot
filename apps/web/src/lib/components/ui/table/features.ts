import {
    type ColumnDef,
    createSortedRowModel,
    type RowData,
    rowSelectionFeature,
    rowSortingFeature,
    sortFn_basic,
    tableFeatures,
} from "@tanstack/svelte-table";

export type TableColumnMeta = {
    align?: "start" | "end";
    class?: string;
};

export const features = tableFeatures({
    rowSortingFeature,
    sortedRowModel: createSortedRowModel(),
    sortFns: { basic: sortFn_basic },
    rowSelectionFeature,
    columnMeta: {} as TableColumnMeta,
});

export type Features = typeof features;
// oxlint-disable-next-line typescript/no-explicit-any
export type TableColumn<T extends RowData> = ColumnDef<Features, T, any>;
