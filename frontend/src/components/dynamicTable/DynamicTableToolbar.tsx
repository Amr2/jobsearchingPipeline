import { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Columns3,
  Download,
  Filter,
  Plus,
  RotateCcw,
  Save,
  Trash2,
  X,
} from "lucide-react";
import type {
  ColumnCategory,
  ColumnDef,
  SavedTableView,
  SortState,
  TableDensity,
} from "./types";

const CATEGORY_ORDER: ColumnCategory[] = [
  "Core",
  "ATS Scores",
  "Matching & Meta",
  "Tracker & Activity",
  "Dates & IDs",
];

interface DynamicTableToolbarProps<T, F = Record<string, unknown>> {
  columns: ColumnDef<T>[];
  visibleColumnIds: string[];
  sort: SortState;
  density: TableDensity;
  savedViews: SavedTableView<F>[];
  activeViewId: string | null;
  totalRows: number;
  filteredRows: number;
  filtersOpen: boolean;
  activeFilterCount: number;
  onToggleFilters: () => void;
  onClearFilters: () => void;
  onToggleSort: (columnId: string) => void;
  onToggleColumn: (columnId: string) => void;
  onMoveColumn: (columnId: string, dir: "up" | "down") => void;
  onShowAllColumns: () => void;
  onResetView: () => void;
  onChangeDensity: (density: TableDensity) => void;
  onApplyView: (viewId: string) => void;
  onSaveCustomView: (name: string) => void;
  onUpdateCustomView: (viewId: string) => void;
  onDeleteCustomView: (viewId: string) => void;
  onExportCsv?: () => void;
  rowNoun?: string;
}

const ACTIVE_BTN = { background: "var(--active)", color: "var(--text)" };

export function DynamicTableToolbar<T, F = Record<string, unknown>>({
  columns,
  visibleColumnIds,
  density,
  savedViews,
  activeViewId,
  totalRows,
  filteredRows,
  filtersOpen,
  activeFilterCount,
  onToggleFilters,
  onClearFilters,
  onToggleColumn,
  onMoveColumn,
  onShowAllColumns,
  onResetView,
  onChangeDensity,
  onApplyView,
  onSaveCustomView,
  onUpdateCustomView,
  onDeleteCustomView,
  onExportCsv,
  rowNoun = "jobs",
}: DynamicTableToolbarProps<T, F>) {
  const [colsOpen, setColsOpen] = useState(false);
  const [colSearch, setColSearch] = useState("");
  const [saveOpen, setSaveOpen] = useState(false);
  const [newViewName, setNewViewName] = useState("");
  const popoverRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!colsOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.stopPropagation();
        setColsOpen(false);
      }
    };
    const onClick = (e: MouseEvent) => {
      if (popoverRef.current && !popoverRef.current.contains(e.target as Node)) {
        setColsOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("mousedown", onClick);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("mousedown", onClick);
    };
  }, [colsOpen]);

  const visibleSet = useMemo(() => new Set(visibleColumnIds), [visibleColumnIds]);
  const colById = useMemo(() => new Map(columns.map((c) => [c.id, c])), [columns]);

  const filteredByCategory = useMemo(() => {
    const q = colSearch.trim().toLowerCase();
    return CATEGORY_ORDER.map((cat) => ({
      category: cat,
      cols: columns.filter(
        (c) =>
          c.category === cat &&
          (!q ||
            c.label.toLowerCase().includes(q) ||
            (c.description || "").toLowerCase().includes(q) ||
            cat.toLowerCase().includes(q))
      ),
    })).filter((g) => g.cols.length > 0);
  }, [colSearch, columns]);

  const activeCustomView = savedViews.find((v) => v.id === activeViewId && !v.builtIn);

  function handleSaveSubmit() {
    const trimmed = newViewName.trim();
    if (!trimmed) return;
    onSaveCustomView(trimmed);
    setNewViewName("");
    setSaveOpen(false);
  }

  return (
    <div className="dt-toolbar">
      {/* Saved views */}
      <div className="dt-views-bar" role="tablist" aria-label="Table views">
        {savedViews.map((v) => {
          const isActive = activeViewId === v.id;
          return (
            <div key={v.id} className={`dt-view-pill ${isActive ? "active" : ""}`}>
              <button
                type="button"
                role="tab"
                aria-selected={isActive}
                className="dt-view-btn"
                title={v.description || `${v.columns.length} columns`}
                onClick={() => onApplyView(v.id)}
              >
                {v.name}
              </button>
              {!v.builtIn && (
                <button
                  type="button"
                  className="dt-view-del"
                  title={`Delete view "${v.name}"`}
                  aria-label={`Delete view ${v.name}`}
                  onClick={() => onDeleteCustomView(v.id)}
                >
                  <Trash2 size={11} />
                </button>
              )}
            </div>
          );
        })}

        {activeCustomView && (
          <button
            type="button"
            className="btn btn-sm btn-ghost"
            onClick={() => onUpdateCustomView(activeCustomView.id)}
            title="Save current columns, sort and filters to this view"
          >
            <Save size={13} />
            Update
          </button>
        )}

        {saveOpen ? (
          <div className="row row-nowrap" style={{ gap: 4 }}>
            <input
              className="input input-sm"
              style={{ width: 150 }}
              placeholder="View name"
              value={newViewName}
              onChange={(e) => setNewViewName(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") handleSaveSubmit();
                if (e.key === "Escape") setSaveOpen(false);
              }}
              autoFocus
            />
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={handleSaveSubmit}
              disabled={!newViewName.trim()}
            >
              Save
            </button>
            <button
              type="button"
              className="btn btn-sm btn-ghost btn-icon"
              onClick={() => setSaveOpen(false)}
              aria-label="Cancel"
            >
              <X size={13} />
            </button>
          </div>
        ) : (
          <button
            type="button"
            className="btn btn-sm btn-ghost btn-icon"
            onClick={() => setSaveOpen(true)}
            title="Save current columns, sort and filters as a new view"
            aria-label="Save as new view"
          >
            <Plus size={14} />
          </button>
        )}
      </div>

      {/* Controls */}
      <div className="dt-controls">
        <span className="subtle small tabular" style={{ marginRight: 6 }}>
          {filteredRows === totalRows
            ? `${totalRows} ${rowNoun}`
            : `${filteredRows} of ${totalRows}`}
        </span>

        <button
          type="button"
          className="btn btn-sm btn-ghost"
          style={filtersOpen ? ACTIVE_BTN : undefined}
          onClick={onToggleFilters}
          aria-expanded={filtersOpen}
        >
          <Filter size={13} />
          Filters
          {activeFilterCount > 0 && <span className="dt-badge">{activeFilterCount}</span>}
        </button>

        {activeFilterCount > 0 && (
          <button type="button" className="btn btn-sm btn-ghost" onClick={onClearFilters}>
            Clear
          </button>
        )}

        <div className="dt-popover-wrap" ref={popoverRef}>
          <button
            type="button"
            className="btn btn-sm btn-ghost"
            style={colsOpen ? ACTIVE_BTN : undefined}
            onClick={() => setColsOpen((o) => !o)}
            aria-expanded={colsOpen}
          >
            <Columns3 size={13} />
            Columns
          </button>

          {colsOpen && (
            <div className="dt-popover">
              <input
                className="input input-sm"
                style={{ marginBottom: 10 }}
                placeholder="Search columns"
                value={colSearch}
                onChange={(e) => setColSearch(e.target.value)}
                autoFocus
              />

              <div className="row row-nowrap" style={{ gap: 4, marginBottom: 12 }}>
                <div className="segmented">
                  <button
                    type="button"
                    className={density === "comfortable" ? "active" : ""}
                    onClick={() => onChangeDensity("comfortable")}
                  >
                    Comfortable
                  </button>
                  <button
                    type="button"
                    className={density === "compact" ? "active" : ""}
                    onClick={() => onChangeDensity("compact")}
                  >
                    Compact
                  </button>
                </div>
                <span className="spacer" />
                <button
                  type="button"
                  className="btn btn-sm btn-ghost btn-icon"
                  onClick={onResetView}
                  title="Reset to default view"
                  aria-label="Reset to default view"
                >
                  <RotateCcw size={13} />
                </button>
                <button type="button" className="btn btn-sm btn-ghost" onClick={onShowAllColumns}>
                  Show all
                </button>
              </div>

              {!colSearch.trim() && (
                <div className="dt-col-section">
                  <div className="dt-col-section-title">Shown · {visibleColumnIds.length}</div>
                  <div className="dt-order-list">
                    {visibleColumnIds.map((id, idx) => {
                      const col = colById.get(id);
                      if (!col) return null;
                      return (
                        <div key={id} className="dt-order-row">
                          <span className="truncate">{col.label}</span>
                          <div className="row row-nowrap" style={{ gap: 0 }}>
                            <button
                              type="button"
                              className="dt-mini-btn"
                              disabled={idx === 0}
                              onClick={() => onMoveColumn(id, "up")}
                              title="Move left"
                              aria-label={`Move ${col.label} left`}
                            >
                              <ArrowUp size={12} />
                            </button>
                            <button
                              type="button"
                              className="dt-mini-btn"
                              disabled={idx === visibleColumnIds.length - 1}
                              onClick={() => onMoveColumn(id, "down")}
                              title="Move right"
                              aria-label={`Move ${col.label} right`}
                            >
                              <ArrowDown size={12} />
                            </button>
                            <button
                              type="button"
                              className="dt-mini-btn"
                              disabled={visibleColumnIds.length <= 1}
                              onClick={() => onToggleColumn(id)}
                              title="Hide"
                              aria-label={`Hide ${col.label}`}
                            >
                              <X size={12} />
                            </button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              <div className="dt-col-list">
                {filteredByCategory.map((group) => (
                  <div key={group.category} style={{ marginBottom: 8 }}>
                    <div className="dt-col-section-title" style={{ padding: "6px 6px 2px" }}>
                      {group.category}
                    </div>
                    {group.cols.map((col) => {
                      const checked = visibleSet.has(col.id);
                      return (
                        <label key={col.id} className="dt-col-row">
                          <input
                            type="checkbox"
                            checked={checked}
                            disabled={checked && visibleColumnIds.length <= 1}
                            onChange={() => onToggleColumn(col.id)}
                          />
                          <div style={{ flex: 1, minWidth: 0 }}>
                            <div style={{ fontSize: 13 }}>{col.label}</div>
                            {col.description && (
                              <div className="subtle" style={{ fontSize: 12 }}>
                                {col.description}
                              </div>
                            )}
                          </div>
                        </label>
                      );
                    })}
                  </div>
                ))}
                {filteredByCategory.length === 0 && (
                  <div className="subtle small" style={{ padding: 8 }}>
                    No columns match.
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {onExportCsv && (
          <button
            type="button"
            className="btn btn-sm btn-ghost"
            onClick={onExportCsv}
            title="Download the current view as CSV"
          >
            <Download size={13} />
            Export
          </button>
        )}
      </div>
    </div>
  );
}
