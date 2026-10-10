import type { ReactNode } from "react";

export type ColumnCategory =
  | "Core"
  | "ATS Scores"
  | "Matching & Meta"
  | "Tracker & Activity"
  | "Dates & IDs";

export type SortDirection = "asc" | "desc";

export interface SortState {
  columnId: string;
  direction: SortDirection;
}

export type TableDensity = "comfortable" | "compact";

export interface ColumnDef<T> {
  id: string;
  label: string;
  category: ColumnCategory;
  description?: string;
  defaultVisible?: boolean;
  sortable?: boolean;
  sortType?: "number" | "string" | "date" | "boolean";
  defaultSortDir?: SortDirection;
  minWidth?: number;
  maxWidth?: number;
  align?: "left" | "right" | "center";
  sortValue?: (row: T) => number | string | boolean | null | undefined;
  csvValue?: (row: T) => string;
  renderCell: (row: T) => ReactNode;
}

export interface SavedTableView<F = Record<string, unknown>> {
  id: string;
  name: string;
  description?: string;
  builtIn?: boolean;
  columns: string[];
  sort: SortState;
  density?: TableDensity;
  filters?: F;
}
