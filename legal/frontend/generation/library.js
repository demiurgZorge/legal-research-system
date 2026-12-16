import { $, add, action, out } from '../core/dom.js'
import { post } from '../core/api.js'
import { run } from '../core/actions.js'
import { codes, input, table, row } from '../lab/ui.js'
import { grid, select, options } from './fields.js'
import { openArticle } from '../articles/reader.js'

function openSource(code, node) {
  if (node.includes(':art-')) return openArticle(node)
  run(async () => {
    const data = await post('generation/source', { code, node })
    const reader = $('reader')
    reader.querySelector('h2').textContent = data.title
    reader.querySelector('small').textContent = node
    reader.querySelector('pre').textContent = data.text
    reader.showModal()
    reader.scrollTop = 0
  }, false)
}

export function library(root, info) {
  const form = add(root, 'form')
  const fields = grid(form)
  codes(add(fields, 'label', 'Кодекс'), false)
  select(fields, 'Вид', 'kind', { concepts: 'Понятия', summaries: 'Резюме' })
  for (const [key, name] of [
    ['node', 'ID статьи или узла'],
    ['text', 'Фрагмент текста'],
    ['version', '№ промпта'],
    ['job', '№ запуска'],
    ['space', 'Модель эмбеддингов'],
    ['model', 'Модель генерации'],
  ])
    input(fields, name, key)
  add(form, 'button', 'Показать')
  const selected = new Set()
  let filter
  form.oninput = () => {
    out.replaceChildren()
    selected.clear()
    filter = null
  }
  form.onsubmit = (e) => {
    e.preventDefault()
    filter = options(form)
    selected.clear()
    load(0)
  }
  function load(offset) {
    const snapshot = filter
    run(async () => {
      const data = await post('generation/list', { ...snapshot, offset })
      if (filter !== snapshot) return
      add(out, 'h3', 'Найдено · ' + data.count)
      if (!data.count) return
      const tools = add(out, 'div')
      const status = add(tools, 'p')
      function update() {
        status.textContent = selected.size
          ? 'Выбрано строк · ' + selected.size
          : 'Операция со всей выборкой · ' + data.count
      }
      const payload = () => ({ ...snapshot, selected: [...selected] })
      const download = action(tools, 'Экспорт CSV', () =>
        run(
          async () => {
            const result = await post('generation/export', payload())
            const a = document.createElement('a')
            a.href = URL.createObjectURL(new Blob([result.csv], { type: 'text/csv;charset=utf-8' }))
            a.download = snapshot.code + '-' + snapshot.kind + '.csv'
            a.click()
            setTimeout(() => URL.revokeObjectURL(a.href), 30000)
          },
          false,
          download,
        ),
      )
      if (info.writable) {
        const remove = action(tools, 'Рассчитать удаление', () =>
          run(
            async () => {
              const request = payload()
              const preview = await post('generation/list', request)
              if (!preview.count || filter !== snapshot) return
              const message =
                'Кодекс ' +
                snapshot.code +
                ' · ' +
                (snapshot.kind === 'concepts' ? 'связей' : 'резюме') +
                ' ' +
                preview.count +
                ' · удаляемых векторов ' +
                preview.vectors +
                '. Для удаления введите ' +
                snapshot.code
              if (prompt(message) !== snapshot.code) return
              await post('generation/delete', {
                ...request,
                token: preview.token,
                confirm: snapshot.code,
              })
              selected.clear()
              load(0)
            },
            false,
            remove,
          ),
        )
        remove.className = 'danger'
      }
      const body = table(out, ['Узел', 'Текст', 'Модель', 'Промпт / запуск'])
      for (const item of data.rows) {
        const [cell, text] = row(body, [
          '',
          '',
          item.space,
          [item.version || '—', item.job || '—'].join(' / '),
        ])
        const check = add(cell, 'input')
        check.type = 'checkbox'
        check.checked = selected.has(item.key)
        check.onchange = () => {
          if (check.checked) selected.add(item.key)
          else selected.delete(item.key)
          update()
        }
        action(cell, item.node, () => openSource(snapshot.code, item.node))
        text.textContent = item.text
      }
      update()
      if (offset) action(out, 'Назад', () => load(offset - 100))
      if (offset + 100 < data.count) action(out, 'Далее', () => load(offset + 100))
    })
  }
}
