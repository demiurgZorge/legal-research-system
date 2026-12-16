import { add, action, out } from '../core/dom.js'
import { post, Superseded } from '../core/api.js'
import { page } from '../core/page.js'
import { table, row, percent, pages } from './ui.js'
import { partLabel } from '../articles/parts.js'
import { openArticle } from '../articles/reader.js'

function ratios(r, missing) {
  const count = r.articles - missing.length
  return r.articles ? count + ' · ' + percent(count / r.articles) : '—'
}
function gaps(root, data, inspect) {
  root.replaceChildren()
  add(root, 'h2', data.name)
  add(root, 'small', 'Модель поиска · ' + data.active + ' · текстовых фрагментов ' + data.fragments)
  for (const [key, label] of [
    ['concepts', 'Понятия'],
    ['summaries', 'Резюме'],
  ]) {
    const models = Object.entries(data.models[key]).map(([model, n]) => model + ' × ' + n)
    add(root, 'p', label + ' · ' + (models.join(', ') || 'нет записей'))
  }
  for (const [key, label] of [
    ['missingConcepts', 'Без понятий'],
    ['missingSummaries', 'Без резюме'],
    ['missingParts', 'Текстовые фрагменты без ссылки из резюме'],
  ]) {
    const ids = data[key]
    const box = add(root, 'details')
    add(box, 'summary', label + ' · ' + ids.length)
    pages(box, ids, (id) => {
      const art = id.split(':').slice(0, 2).join(':')
      action(box, [art, partLabel(id)].filter(Boolean).join(' · '), () =>
        key === 'missingParts' ? openArticle(id) : inspect(art),
      )
    })
  }
  root.scrollIntoView({ block: 'nearest' })
}

export async function inventory(root, inspect) {
  add(
    root,
    'small',
    'Покрытие по всем моделям · выберите кодекс, чтобы увидеть пропуски и распределение по моделям.',
  )
  const body = table(out, [
    'Кодекс',
    'Статей',
    'Пунктов¹',
    'Абзацев',
    'Понятий',
    'Резюме',
    'С понятиями',
    'С резюме',
  ])
  add(
    out,
    'small',
    '¹ Включая подпункты. Доля считается от числа статей графа. Для фрагментов учитываются point_id и source_node_ids.',
  )
  const detail = add(out, 'div')
  for (const [code, name] of Object.entries(page.info.sources)) {
    const cells = row(body, [name, '…', '', '', '', '', '', ''])
    try {
      const data = await post('lab/inventory', { code })
      cells[0].replaceChildren()
      action(cells[0], name, () => gaps(detail, data, inspect))
      const values = [
        data.articles,
        data.points,
        data.paragraphs,
        data.concepts,
        data.summaries,
        ratios(data, data.missingConcepts),
        ratios(data, data.missingSummaries),
      ]
      values.forEach((value, i) => (cells[i + 1].textContent = value))
    } catch (error) {
      if (error instanceof Superseded) throw error
      cells[1].textContent = error.message
    }
  }
}
