import React, { useMemo, useState } from 'react';
import { EmptyState, LoadingSpinner } from './UIPrimitives';

export default function DataTable({
  columns,
  rows,
  rowKey,
  loading = false,
  emptyTitle = 'No records found',
  emptyDescription = '',
  page,
  totalPages,
  totalItems,
  onPageChange,
  interactive = true,
  selectable = false,
  selectedRowKey = null,
  onRowSelect,
  initialSortKey = '',
  initialSortDir = 'asc',
}) {
  const [sortState, setSortState] = useState({
    key: initialSortKey,
    dir: initialSortDir,
  });

  const sortedRows = useMemo(() => {
    if (!rows || rows.length === 0 || !sortState.key) return rows || [];
    const activeCol = columns.find((c) => c.key === sortState.key);
    if (!activeCol || !activeCol.sortable) return rows;
    const copy = [...rows];
    copy.sort((a, b) => {
      const va = activeCol.sortValue ? activeCol.sortValue(a) : a[activeCol.key];
      const vb = activeCol.sortValue ? activeCol.sortValue(b) : b[activeCol.key];
      if (va === vb) return 0;
      if (va === null || va === undefined) return 1;
      if (vb === null || vb === undefined) return -1;
      if (typeof va === 'number' && typeof vb === 'number') {
        return sortState.dir === 'asc' ? va - vb : vb - va;
      }
      const cmp = String(va).localeCompare(String(vb), undefined, {
        numeric: true,
        sensitivity: 'base',
      });
      return sortState.dir === 'asc' ? cmp : -cmp;
    });
    return copy;
  }, [rows, columns, sortState]);

  const handleSort = (colKey) => {
    setSortState((prev) => {
      if (prev.key === colKey) {
        return { key: colKey, dir: prev.dir === 'asc' ? 'desc' : 'asc' };
      }
      return { key: colKey, dir: 'asc' };
    });
  };

  if (loading) {
    return <LoadingSpinner />;
  }

  if (!rows || rows.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  }

  const tableClasses = [
    'data-table',
    interactive ? 'table-interactive' : '',
    selectable ? 'table-selectable' : '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <div>
      <div className="table-wrapper">
        <table className={tableClasses}>
          <thead>
            <tr>
              {columns.map((col) => {
                const isSorted = sortState.key === col.key;
                return (
                  <th key={col.key} className={col.headerClassName || ''}>
                    {col.sortable ? (
                      <button
                        type="button"
                        className="sortable-th-btn"
                        onClick={() => handleSort(col.key)}
                      >
                        <span>{col.label}</span>
                        <span className="sort-indicator" aria-hidden="true">
                          {isSorted ? (sortState.dir === 'asc' ? '↑' : '↓') : '↕'}
                        </span>
                      </button>
                    ) : (
                      col.label
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {sortedRows.map((row, index) => {
              const key = rowKey ? rowKey(row, index) : index;
              const isSelected = selectable && selectedRowKey === key;
              return (
                <tr
                  key={key}
                  className={isSelected ? 'selected' : undefined}
                  onClick={selectable && onRowSelect ? () => onRowSelect(row, key) : undefined}
                >
                  {columns.map((col) => (
                    <td key={col.key} className={col.cellClassName || ''}>
                      {col.render ? col.render(row) : row[col.key]}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {totalPages && totalPages > 1 ? (
        <div className="pagination-bar no-print">
          <span>
            Page <strong className="mono-cell">{page}</strong> of{' '}
            <strong className="mono-cell">{totalPages}</strong>
            {typeof totalItems === 'number' ? (
              <span className="mono-cell"> ({totalItems} total)</span>
            ) : null}
          </span>
          <div className="table-actions">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={page <= 1}
              onClick={() => onPageChange?.(page - 1)}
            >
              Previous
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={page >= totalPages}
              onClick={() => onPageChange?.(page + 1)}
            >
              Next
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
