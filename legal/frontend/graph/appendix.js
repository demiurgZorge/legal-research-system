import { out, add } from '../core/dom.js'
import { tool } from '../core/api.js'
import { run } from '../core/actions.js'

function table(root, rows) {
  const box = add(root, 'div')
  box.className = 'scroll'
  const grid = add(box, 'table')
  for (const row of rows) {
    const tr = add(grid, 'tr')
    for (const cell of row) add(tr, 'td', cell ?? '')
  }
}
function tableName(t) {
  return ['Таблица ' + t.table_number, t.title].filter(Boolean).join(' · ')
}
function appendixPage(root, data) {
  if (!data.rows?.length) {
    add(root, 'p', 'Нет строк')
    return
  }
  table(
    root,
    data.rows.map((r) => r.cells),
  )
  if (data.has_more) {
    const b = add(root, 'button', 'Следующие строки')
    b.onclick = () =>
      run(async () => {
        const page = await tool('get_appendix_table', {
          table_id: data.table_id,
          start_row: data.next_start_row,
        })
        b.remove()
        appendixPage(root, page)
      }, false)
  }
}
export function renderAppendix(data) {
  if (data.tables) {
    for (const t of data.tables) {
      const b = add(out, 'button', tableName(t))
      b.className = 'line'
      b.onclick = () =>
        run(async () => renderTable(await tool('get_appendix_table', { table_id: t.table_id })))
    }
  } else if (data.rows) {
    add(out, 'h3', tableName(data))
    appendixPage(out, data)
  } else if (data.matches) {
    add(out, 'p', 'Показано ' + data.matches.length + ' из ' + data.total_matches)
    for (const m of data.matches) {
      add(out, 'h3', tableName(m) + ' · строка ' + m.row_number)
      table(out, [m.row])
      if (m.context_rows?.length) {
        const d = add(out, 'details')
        add(d, 'summary', 'Соседние строки')
        table(
          d,
          m.context_rows.map((r) => r.cells),
        )
      }
    }
  }
}
function renderTable(data) {
  if (data.status !== 'ok') return add(out, 'p', data.message || 'Ничего не найдено')
  renderAppendix(data)
}
