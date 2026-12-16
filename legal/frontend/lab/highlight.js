import { add } from '../core/dom.js'
import { partLabel } from '../articles/parts.js'

function segments(data) {
  const tokens = data.text.split(/^[^\r\n]*?\[id: ([a-z]+:art-[^\s\]]+)\][ \t]*\r?$/gm)
  if (tokens.length === 1) return [{ id: data.article, text: data.text }]
  const parts = []
  if (tokens[0].trim()) parts.push({ id: data.article, text: tokens[0] })
  for (let i = 1; i < tokens.length; i += 2)
    parts.push({ id: tokens[i], text: tokens[i + 1].trim() })
  return parts
}

export function articleColumns(root, data, open) {
  const columns = add(root, 'div')
  columns.className = 'lab-columns'
  const [source, concepts, summaries] = [
    'Текст',
    'Понятия · ' + data.concepts.length,
    'Резюме · ' + data.summaries.length,
  ].map((label) => {
    const pane = add(columns, 'div')
    add(pane, 'h3', label)
    return pane
  })
  const entries = []
  function entry(parent, text, ids, term = '') {
    const item = add(parent, 'button', text)
    item.className = 'lab-entry'
    const entry = { item, ids, term: term.toLowerCase(), text: text.toLowerCase() }
    entries.push(entry)
    const select = () => {
      for (const other of entries) {
        const match =
          entry === other ||
          (entry.term || other.term
            ? (!entry.term || !other.term) &&
              (entry.term ? other.text.includes(entry.term) : entry.text.includes(other.term))
            : ids.some((id) =>
                other.ids.some((x) => id === x || id.startsWith(x + ':') || x.startsWith(id + ':')),
              ))
        other.item.classList.toggle('linked', match)
      }
    }
    item.onfocus = select
    item.onmouseenter = select
    item.onclick = select
    return item
  }
  for (const part of segments(data))
    entry(source, [partLabel(part.id), part.text].filter(Boolean).join('\n'), [part.id])
  for (const c of data.concepts) {
    const exact = (c.node_ids || []).filter((id) => id !== data.article)
    const b = entry(concepts, c.concept, exact, exact.length ? '' : c.concept)
    if (exact.length) add(b, 'small', exact.map(partLabel).join(' · '))
    add(b, 'small', c.article_ids.length + ' ст. · ' + c.model + ' ↗')
    b.onclick = () => open('concept', c.id)
  }
  for (const s of data.summaries) {
    const b = entry(summaries, [partLabel(s.point_id), s.summary].filter(Boolean).join('\n'), [
      s.point_id,
      ...(s.source_node_ids || []),
    ])
    add(b, 'small', s.model + ' ↗')
    b.onclick = () => open('summary', s.id)
  }
  for (const pane of [concepts, summaries])
    if (pane.childElementCount === 1) add(pane, 'small', 'Нет записей')
  add(
    root,
    'small',
    'Наведите курсор или выберите текст. Резюме связаны по адресам. У понятий с адресом фрагмента подсвечивается источник. Для остальных показаны буквальные совпадения. Стрелка открывает связи.',
  )
}
