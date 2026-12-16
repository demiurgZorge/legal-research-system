import { $, out, add, action } from '../core/dom.js'
import { run } from '../core/actions.js'
import { syncControls } from '../jobs/controls.js'
import { enqueue } from '../jobs/submit.js'
import { caseRequest, readCase } from './reader.js'

export function showCase() {
  return run(async () => renderCase(await caseRequest('list')))
}
export function renderCase(data) {
  const head = add(out, 'article')
  add(head, 'h2', 'Дело «' + $('dialog').value + '» · документов ' + data.files.length)
  if (!data.files.length) add(head, 'p', 'Выберите файлы и сохраните их в дело.')
  if (data.summary) add(head, 'pre', data.summary)
  if (data.stale) add(head, 'p', 'Материалы изменились. Обновите обзор дела.')
  for (const file of data.files) {
    const card = add(out, 'article')
    add(card, 'h3', file.name)
    add(
      card,
      'small',
      'Документ № ' +
        file.id +
        ' · фрагментов ' +
        file.total +
        ' · ' +
        (file.model || 'Без исследования'),
    )
    if (file.summary) add(card, 'pre', file.summary)
    const row = add(card, 'div')
    row.className = 'row'
    const number = add(row, 'input')
    number.type = 'number'
    number.min = 1
    number.max = file.total
    number.value = 1
    number.setAttribute('aria-label', 'Номер фрагмента')
    action(row, 'Читать с фрагмента', () =>
      readCase({ document_id: file.id, start: Number(number.value) }),
    )
    const study = action(row, file.summary ? 'Исследовать заново' : 'Исследовать документ', () =>
      enqueue('case/study', { document_id: file.id }),
    )
    study.setAttribute('data-study', file.id)
  }
  syncControls()
}
export function bindDocuments() {
  $('contents').onclick = showCase
  $('brief').onclick = () => enqueue('case/brief', {})
  $('caseSearch').onsubmit = (e) => {
    e.preventDefault()
    readCase({ query: $('phrase').value })
  }
}
