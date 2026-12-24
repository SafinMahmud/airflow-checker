/** AG Grid with our look and one behaviour added: moving the focus, by mouse or arrow keys, selects the row. */
import { themeQuartz, type GridApi } from 'ag-grid-community'
import { AgGridReact, type AgGridReactProps } from 'ag-grid-react'

const theme = themeQuartz.withParams({
  fontFamily: "'Barlow Semi Condensed', sans-serif", fontSize: 14, headerFontSize: 13, headerFontWeight: 600,
  foregroundColor: '#17222c', headerTextColor: '#3d4d5a', backgroundColor: '#ffffff', headerBackgroundColor: '#f3f6f8',
  borderColor: '#d3dbe1', accentColor: '#1b4f7f', selectedRowBackgroundColor: '#dce9f4', rowHoverColor: '#eef4f9',
  rowHeight: 28, headerHeight: 32, spacing: 5, wrapperBorderRadius: 0, wrapperBorder: false,
})

export default function DataGrid<T>({ onPick, ...props }: AgGridReactProps<T> & { onPick?: (row: T) => void }) {
  return (
    <div className="grid">
      <AgGridReact<T>
        theme={theme} animateRows={false}
        rowSelection={onPick ? { mode: 'singleRow', checkboxes: false, enableClickSelection: true } : undefined}
        onCellFocused={onPick && (({ rowIndex, rowPinned, api }) => {
          if (rowIndex === null || rowPinned) return
          const node = (api as GridApi<T>).getDisplayedRowAtIndex(rowIndex)
          if (!node?.data) return
          node.setSelected(true, true)
          onPick(node.data)
        })}
        {...props}
      />
    </div>
  )
}
