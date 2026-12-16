import { action, add } from '../core/dom.js'
import { openArticle } from '../articles/reader.js'

const kinds = {
  review: 'Обзор',
  plenum: 'Постановление Пленума',
  presidium: 'Постановление Президиума',
  decision: 'Судебное решение',
}

export function heading(root, doc) {
  add(
    root,
    'small',
    [
      kinds[doc.kind],
      doc.category,
      doc.year,
      doc.coverage === 'partial' ? 'Частичный разбор' : 'Полный разбор',
    ].join(' · '),
  )
  add(root, 'h3', doc.title)
  add(root, 'p', doc.source)
}

export function position(root, p, expanded = false) {
  const card = add(root, 'details')
  card.open = expanded
  add(card, 'summary', p.question)
  function section(title, items) {
    if (!items?.length) return
    add(card, 'h4', title)
    for (const value of items) add(card, 'p', value)
  }
  section('Позиция источника', [p.conclusion])
  section('Условия и исключения', p.conditions)
  section('Обстоятельства', p.facts)
  if (p.court_error) section('Ошибка суда', [p.court_error])
  if (p.outcome) section('Исход дела', [p.outcome])
  for (const part of p.excerpts) {
    add(card, 'strong', part.locator)
    add(card, 'pre', part.quote)
  }
  for (const id of p.nodes) action(card, id, () => openArticle(id))
  section('Ссылки в документе', p.references)
  section('Фразы для поиска', p.queries)
}
