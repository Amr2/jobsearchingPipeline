import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { ArrowDown, ArrowUp, ArrowUpDown, ChevronLeft, ChevronRight } from "lucide-react";
import type { ColumnDef, SortState, TableDensity } from "./types";

interface DynamicDataTableProps<T> {
  rows: T[];
  rowKey: (row: T) => string | number;
  columns: ColumnDef<T>[];
  sort: SortState;
  density: TableDensity;
  onToggleSort: (columnId: string) => void;
  renderActions?: (row: T) => ReactNode;
  actionsLabel?: string;
  emptyMessage?: string;
  emptyState?: ReactNode;
}

export function DynamicDataTable<T>({
  rows,
  rowKey,
  columns,
  sort,
  density,
  onToggleSort,
  renderActions,
  actionsLabel = "Actions",
  emptyMessage = "No matching records.",
  emptyState,
}: DynamicDataTableProps<T>) {
  const [pageSize, setPageSize] = useState<number>(50);
  const [page, setPage] = useState<number>(1);

  const effectivePageSize = pageSize <= 0 ? Math.max(1, rows.length) : pageSize;
  const totalPages = Math.max(1, Math.ceil(rows.length / effectivePageSize));

  useEffect(() => {
    if (page > totalPages) {
      setPage(1);
    }
  }, [page, totalPages]);

  const safePage = Math.min(page, totalPages);
  const startIdx = (safePage - 1) * effectivePageSize;
  const pagedRows =
    pageSize <= 0 ? rows : rows.slice(startIdx, startIdx + effectivePageSize);

  if (rows.length === 0) {
    return emptyState ? <>{emptyState}</> : <div className="empty">{emptyMessage}</div>;
  }

  return (
    <div>
      <div className="table-wrap">
        <table className={density === "compact" ? "dt-compact" : ""}>
          <thead>
            <tr>
              {columns.map((col) => {
                const isSortable = col.sortable !== false && Boolean(col.sortValue);
                const isSorted = sort.columnId === col.id;
                const ariaSort = isSorted
                  ? sort.direction === "asc"
                    ? "ascending"
                    : "descending"
                  : "none";
                return (
                  <th
                    key={col.id}
                    aria-sort={isSortable ? ariaSort : undefined}
                    style={{
                      minWidth: col.minWidth,
                      maxWidth: col.maxWidth,
                      textAlign: col.align || "left",
                    }}
                  >
                    {isSortable ? (
                      <button
                        type="button"
                        className={`th-sort-btn ${isSorted ? "active" : ""}`}
                        onClick={() => onToggleSort(col.id)}
                        title={col.description || `Sort by ${col.label}`}
                      >
                        <span>{col.label}</span>
                        {isSorted ? (
                          sort.direction === "asc" ? (
                            <ArrowUp size={12} />
                          ) : (
                            <ArrowDown size={12} />
                          )
                        ) : (
                          <ArrowUpDown size={12} className="th-sort-idle" />
                        )}
                      </button>
                    ) : (
                      <span>{col.label}</span>
                    )}
                  </th>
                );
              })}
              {renderActions && (
                <th style={{ textAlign: "right" }}>
                  {actionsLabel ? actionsLabel : <span className="sr-only">Actions</span>}
                </th>
              )}
            </tr>
          </thead>
          <tbody>
            {pagedRows.map((row) => (
              <tr key={rowKey(row)}>
                {columns.map((col) => (
                  <td
                    key={col.id}
                    style={{
                      minWidth: col.minWidth,
                      maxWidth: col.maxWidth,
                      textAlign: col.align || "left",
                    }}
                  >
                    {col.renderCell(row)}
                  </td>
                ))}
                {renderActions && <td style={{ textAlign: "right" }}>{renderActions(row)}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination Footer */}
      {rows.length > 25 && (
        <div className="dt-pagination">
          <div className="row">
            <span className="tabular">
              {startIdx + 1}–{Math.min(startIdx + pagedRows.length, rows.length)} of {rows.length}
            </span>
            <select
              className="select select-sm"
              style={{ width: "auto" }}
              aria-label="Rows per page"
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setPage(1);
              }}
            >
              <option value={25}>25 per page</option>
              <option value={50}>50 per page</option>
              <option value={100}>100 per page</option>
              <option value={0}>Show all</option>
            </select>
          </div>

          {totalPages > 1 && (
            <div className="row">
              <span className="tabular">
                Page {safePage} of {totalPages}
              </span>
              <button
                type="button"
                className="btn btn-sm btn-icon"
                disabled={safePage <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                aria-label="Previous page"
              >
                <ChevronLeft size={14} />
              </button>
              <button
                type="button"
                className="btn btn-sm btn-icon"
                disabled={safePage >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                aria-label="Next page"
              >
                <ChevronRight size={14} />
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
