import React from 'react';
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
}) {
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
              {columns.map((col) => (
                <th key={col.key} className={col.headerClassName || ''}>
                  {col.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => {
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
        <div className="pagination-bar">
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
