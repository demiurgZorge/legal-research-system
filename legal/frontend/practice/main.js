import { analyzeForm, openDraft } from './analyze.js'
import { $, out, action, add } from '../core/dom.js'
import { run } from '../core/actions.js'
import { post } from '../core/api.js'
import { heading, position } from './cards.js'
import { download, importer } from './import.js'

async function catalog() {
  const docs = await post('practice/catalog')
  if (!docs.length) add(out, 'p', 'Добавьте первый документ во вкладке «Импорт JSON».')
  for (const item of docs) {
    const card = add(out, 'article')
    const doc = item.body
    heading(card, doc)
    add(card, 'small', doc.id + ' · позиций ' + item.total + ' · ' + item.model)
    action(card, 'Открыть', () =>
      run(async () => {
        const full = await post('practice/document', { id: doc.id })
        heading(out, full)
        action(out, 'Скачать JSON', () => download(full.id + '.json', full))
        for (const p of full.positions) position(out, p)
      }),
    )
  }
}
function search(root) {
  const form = add(root, 'form')
  form.className = 'row'
  const field = add(form, 'input')
  field.placeholder = 'Вопрос, обстоятельства или ID нормы, например gk:art-366'
  field.required = true
  add(form, 'button', 'Найти')
  form.onsubmit = (e) => {
    e.preventDefault()
    run(
      async () => {
        const rows = await post('practice/search', { query: field.value })
        if (!rows.length)
          add(out, 'p', 'Совпадений нет. Проверьте адрес нормы или модель эмбеддингов.')
        for (const item of rows) {
          const card = add(out, 'article')
          add(card, 'small', item.source)
          action(card, item.question, () =>
            run(async () => {
              const data = await post('practice/read', { id: item.position_id })
              heading(out, data.document)
              position(out, data.position, true)
            }),
          )
        }
      },
      true,
      e.submitter,
    )
  }
}
export function openPractice(jobId) {
  const tabs = $('practiceTabs'),
    root = $('practiceForm')
  tabs.replaceChildren()
  function show(button, draw) {
    root.replaceChildren()
    for (const tab of tabs.children) tab.classList.toggle('active', tab === button)
    run(() => draw(root))
  }
  for (const [label, draw] of [
    ['Каталог', catalog],
    ['Поиск', search],
    ['Импорт JSON', importer],
    ['Обработать агентом', analyzeForm],
  ]) {
    const button = action(tabs, label, () => show(button, draw))
  }
  if (jobId) show(tabs.lastChild, (root) => openDraft(root, jobId))
  else show(tabs.firstChild, catalog)
}
