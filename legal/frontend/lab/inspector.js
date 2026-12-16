import { add, action, out } from '../core/dom.js'
import { post } from '../core/api.js'
import { run } from '../core/actions.js'
import { partLabel, cleanText } from '../articles/parts.js'
import { openArticle } from '../articles/reader.js'
import { codes, input, pages } from './ui.js'
import { articleColumns } from './highlight.js'

export function inspector(root, initial) {
  const form = add(root, 'form')
  form.className = 'row'
  const code = codes(form, false)
  const field = input(form, 'Статья', 'number')
  field.placeholder = '379 или nk:art-379'
  field.required = true
  add(form, 'button', 'Открыть')
  const history = []
  function open(kind, id, back = false) {
    if (!back) history.push({ kind, id })
    run(async () => {
      const data = await post('lab/' + kind, kind === 'article' ? { article: id } : { id })
      if (history.length > 1)
        action(out, '← Назад', () => {
          history.pop()
          const last = history.at(-1)
          open(last.kind, last.id, true)
        })
      if (kind === 'article') {
        code.value = id.split(':')[0]
        field.value = id.split(':art-')[1]
        add(out, 'h2', data.title)
        add(out, 'small', id)
        articleColumns(out, data, open)
      } else showRelations(kind, data, open)
    })
  }
  form.onsubmit = (e) => {
    e.preventDefault()
    const raw = field.value.trim()
    open('article', raw.includes(':') ? raw : code.value + ':art-' + raw)
  }
  if (initial) open('article', initial)
}

function showRelations(kind, data, open) {
  const item = data.item
  add(out, 'h2', item.concept || item.summary)
  add(out, 'small', item.code + ' · ' + item.model)
  if (kind === 'summary') {
    add(out, 'h3', partLabel(item.point_id) || item.point_id)
    if (item.source_text) add(out, 'pre', cleanText(item.source_text))
    action(out, 'Открыть норму', () => openArticle(item.point_id))
  }
  const ids = item.article_ids || [item.article_id]
  add(out, 'h3', 'Связанные статьи · ' + ids.length)
  pages(out, ids, (id) => action(out, data.titles[id] || id, () => open('article', id)))
  for (const [label, items, method] of [
    [
      kind === 'concept' ? 'Общие статьи с другими понятиями' : 'Понятия статьи',
      data.related,
      'concept',
    ],
    ['Близкие понятия', data.nearby.concept, 'concept'],
    ['Близкие резюме', data.nearby.summary, 'summary'],
  ]) {
    if (!items) continue
    add(out, 'h3', label + ' · ' + items.length)
    pages(out, items, (r) => {
      const button = action(out, r.concept || r.summary, () => open(method, r.id))
      button.className = 'lab-entry'
      const relation =
        r.distance != null
          ? 'Расстояние ' + r.distance.toFixed(4)
          : r.article_ids.filter((i) => ids.includes(i)).join(', ')
      add(button, 'small', [r.point_id || r.code, r.model, relation].join(' · '))
    })
  }
}
