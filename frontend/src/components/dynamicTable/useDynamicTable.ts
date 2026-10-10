import { useCallback, useEffect, useMemo, useState } from "react";
import type { ColumnDef, SavedTableView, SortDirection, SortState, TableDensity } from "./types";

interface PersistedState<F> {
  visibleColumns: string[];
  sort: SortState;
  density: TableDensity;
  activeViewId: string | null;
  customViews: SavedTableView<F>[];
}

function defaultSortDirFor<T>(col: ColumnDef<T> | undefined): SortDirection {
  if (!col) return "desc";
  if (col.defaultSortDir) return col.defaultSortDir;
  if (col.sortType === "string") return "asc";
  return "desc";
}

function sanitizeColumnIds<T>(ids: string[], allColumns: ColumnDef<T>[]): string[] {
  const validSet = new Set(allColumns.map((c) => c.id));
  const seen = new Set<string>();
  const cleaned: string[] = [];
  for (const id of ids) {
    if (validSet.has(id) && !seen.has(id)) {
      seen.add(id);
      cleaned.push(id);
    }
  }
  return cleaned;
}

export function sortRows<T>(rows: T[], columns: ColumnDef<T>[], sort: SortState): T[] {
  const col = columns.find((c) => c.id === sort.columnId && c.sortable !== false);
  if (!col || !col.sortValue) return rows;

  const extractor = col.sortValue;
  const dir = sort.direction === "asc" ? 1 : -1;

  const indexed = rows.map((row, idx) => ({
    row,
    idx,
    val: extractor(row),
  }));

  indexed.sort((a, b) => {
    const aEmpty = a.val === null || a.val === undefined || a.val === "";
    const bEmpty = b.val === null || b.val === undefined || b.val === "";
    if (aEmpty && bEmpty) return a.idx - b.idx;
    if (aEmpty) return 1;
    if (bEmpty) return -1;

    let cmp = 0;
    if (col.sortType === "date") {
      const aMs = typeof a.val === "number" ? a.val : Date.parse(String(a.val));
      const bMs = typeof b.val === "number" ? b.val : Date.parse(String(b.val));
      const aBad = Number.isNaN(aMs);
      const bBad = Number.isNaN(bMs);
      if (aBad && bBad) cmp = 0;
      else if (aBad) return 1;
      else if (bBad) return -1;
      else cmp = aMs - bMs;
    } else if (typeof a.val === "number" && typeof b.val === "number") {
      cmp = a.val - b.val;
    } else if (typeof a.val === "boolean" && typeof b.val === "boolean") {
      cmp = Number(a.val) - Number(b.val);
    } else {
      cmp = String(a.val).localeCompare(String(b.val), undefined, {
        sensitivity: "base",
        numeric: true,
      });
    }

    if (cmp !== 0) return cmp * dir;
    return a.idx - b.idx;
  });

  return indexed.map((entry) => entry.row);
}

export function exportVisibleCsv<T>(
  filename: string,
  rows: T[],
  visibleColumns: ColumnDef<T>[]
): void {
  const escapeCsv = (raw: string): string => {
    if (/[",\n\r]/.test(raw)) {
      return `"${raw.replace(/"/g, '""')}"`;
    }
    return raw;
  };

  const headers = visibleColumns.map((col) => escapeCsv(col.label)).join(",");
  const lines = rows.map((row) =>
    visibleColumns
      .map((col) => {
        if (col.csvValue) return escapeCsv(col.csvValue(row));
        if (col.sortValue) {
          const v = col.sortValue(row);
          if (v === null || v === undefined) return "";
          if (typeof v === "boolean") return v ? "Yes" : "No";
          return escapeCsv(String(v));
        }
        return "";
      })
      .join(",")
  );

  const blob = new Blob([[headers, ...lines].join("\r\n")], {
    type: "text/csv;charset=utf-8;",
  });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
}

interface UseDynamicTableOptions<T, F> {
  storageKey: string;
  columns: ColumnDef<T>[];
  presets: SavedTableView<F>[];
  defaultSort: SortState;
}

export function useDynamicTable<T, F = Record<string, unknown>>({
  storageKey,
  columns,
  presets,
  defaultSort,
}: UseDynamicTableOptions<T, F>) {
  const defaultVisibleIds = useMemo(() => {
    const firstPresetCols = presets[0]?.columns;
    if (firstPresetCols && firstPresetCols.length > 0) {
      return sanitizeColumnIds(firstPresetCols, columns);
    }
    return columns.filter((c) => c.defaultVisible).map((c) => c.id);
  }, [columns, presets]);

  const [state, setState] = useState<PersistedState<F>>(() => {
    const fallback: PersistedState<F> = {
      visibleColumns: defaultVisibleIds,
      sort: defaultSort,
      density: presets[0]?.density || "comfortable",
      activeViewId: presets[0]?.id ?? null,
      customViews: [],
    };
    try {
      const raw = window.localStorage.getItem(storageKey);
      if (!raw) return fallback;
      const parsed = JSON.parse(raw) as Partial<PersistedState<F>>;
      const cols = sanitizeColumnIds(parsed.visibleColumns || [], columns);
      const validColIds = new Set(columns.map((c) => c.id));
      const sortCol =
        parsed.sort?.columnId && validColIds.has(parsed.sort.columnId)
          ? parsed.sort.columnId
          : defaultSort.columnId;
      const sortDir: SortDirection =
        parsed.sort?.direction === "asc" || parsed.sort?.direction === "desc"
          ? parsed.sort.direction
          : defaultSort.direction;
      const customViews = Array.isArray(parsed.customViews)
        ? parsed.customViews
            .filter((v) => v && v.id && v.name && Array.isArray(v.columns))
            .map((v) => ({
              ...v,
              columns: sanitizeColumnIds(v.columns, columns),
            }))
            .filter((v) => v.columns.length > 0)
        : [];
      return {
        visibleColumns: cols.length > 0 ? cols : defaultVisibleIds,
        sort: { columnId: sortCol, direction: sortDir },
        density: parsed.density === "compact" ? "compact" : "comfortable",
        activeViewId: typeof parsed.activeViewId === "string" ? parsed.activeViewId : null,
        customViews,
      };
    } catch {
      return fallback;
    }
  });

  useEffect(() => {
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(state));
    } catch {
      // Ignore quota / privacy mode storage errors cleanly
    }
  }, [storageKey, state]);

  const savedViews = useMemo(
    () => [...presets, ...state.customViews],
    [presets, state.customViews]
  );

  const visibleColumnDefs = useMemo(() => {
    const byId = new Map(columns.map((c) => [c.id, c]));
    return state.visibleColumns
      .map((id) => byId.get(id))
      .filter((col): col is ColumnDef<T> => Boolean(col));
  }, [columns, state.visibleColumns]);

  const toggleSort = useCallback(
    (columnId: string) => {
      const col = columns.find((c) => c.id === columnId);
      if (col && col.sortable === false) return;
      setState((prev) => {
        const nextDir: SortDirection =
          prev.sort.columnId === columnId
            ? prev.sort.direction === "asc"
              ? "desc"
              : "asc"
            : defaultSortDirFor(col);
        return {
          ...prev,
          sort: { columnId, direction: nextDir },
        };
      });
    },
    [columns]
  );

  const setSort = useCallback((nextSort: SortState) => {
    setState((prev) => ({ ...prev, sort: nextSort }));
  }, []);

  const toggleColumn = useCallback((columnId: string) => {
    setState((prev) => {
      const exists = prev.visibleColumns.includes(columnId);
      if (exists && prev.visibleColumns.length <= 1) {
        return prev;
      }
      const nextCols = exists
        ? prev.visibleColumns.filter((id) => id !== columnId)
        : [...prev.visibleColumns, columnId];
      return {
        ...prev,
        visibleColumns: nextCols,
        activeViewId: null,
      };
    });
  }, []);

  const moveColumn = useCallback((columnId: string, dir: "up" | "down") => {
    setState((prev) => {
      const idx = prev.visibleColumns.indexOf(columnId);
      if (idx === -1) return prev;
      const target = dir === "up" ? idx - 1 : idx + 1;
      if (target < 0 || target >= prev.visibleColumns.length) return prev;
      const copy = [...prev.visibleColumns];
      const [removed] = copy.splice(idx, 1);
      copy.splice(target, 0, removed);
      return {
        ...prev,
        visibleColumns: copy,
        activeViewId: null,
      };
    });
  }, []);

  const showAllColumns = useCallback(() => {
    setState((prev) => ({
      ...prev,
      visibleColumns: columns.map((c) => c.id),
      activeViewId: null,
    }));
  }, [columns]);

  const resetView = useCallback(() => {
    const first = presets[0];
    setState((prev) => ({
      ...prev,
      visibleColumns: first ? sanitizeColumnIds(first.columns, columns) : defaultVisibleIds,
      sort: first?.sort || defaultSort,
      density: first?.density || "comfortable",
      activeViewId: first?.id ?? null,
    }));
  }, [columns, defaultSort, defaultVisibleIds, presets]);

  const setDensity = useCallback((density: TableDensity) => {
    setState((prev) => ({ ...prev, density }));
  }, []);

  const applyView = useCallback(
    (viewId: string): F | undefined => {
      const found = savedViews.find((v) => v.id === viewId);
      if (!found) return undefined;
      const cols = sanitizeColumnIds(found.columns, columns);
      setState((prev) => ({
        ...prev,
        visibleColumns: cols.length > 0 ? cols : prev.visibleColumns,
        sort: found.sort || prev.sort,
        density: found.density || prev.density,
        activeViewId: found.id,
      }));
      return found.filters;
    },
    [columns, savedViews]
  );

  const saveCustomView = useCallback((name: string, filters?: F) => {
    const trimmed = name.trim();
    if (!trimmed) return;
    const id = `custom_${Date.now()}`;
    setState((prev) => ({
      ...prev,
      activeViewId: id,
      customViews: [
        ...prev.customViews,
        {
          id,
          name: trimmed,
          builtIn: false,
          columns: [...prev.visibleColumns],
          sort: { ...prev.sort },
          density: prev.density,
          filters,
        },
      ],
    }));
  }, []);

  const updateCustomView = useCallback((viewId: string, filters?: F) => {
    setState((prev) => ({
      ...prev,
      customViews: prev.customViews.map((v) =>
        v.id === viewId
          ? {
              ...v,
              columns: [...prev.visibleColumns],
              sort: { ...prev.sort },
              density: prev.density,
              filters,
            }
          : v
      ),
    }));
  }, []);

  const deleteCustomView = useCallback((viewId: string) => {
    setState((prev) => ({
      ...prev,
      activeViewId: prev.activeViewId === viewId ? null : prev.activeViewId,
      customViews: prev.customViews.filter((v) => v.id !== viewId),
    }));
  }, []);

  return {
    visibleColumnIds: state.visibleColumns,
    visibleColumnDefs,
    sort: state.sort,
    density: state.density,
    activeViewId: state.activeViewId,
    savedViews,
    toggleSort,
    setSort,
    toggleColumn,
    moveColumn,
    showAllColumns,
    resetView,
    setDensity,
    applyView,
    saveCustomView,
    updateCustomView,
    deleteCustomView,
  };
}
