import { cleanText, referenceLabel, sourceId } from '../articles/parts.js'
import { add } from '../core/dom.js'
import { caption } from '../articles/titles.js'
import { article } from '../articles/reader.js'

export function showSpecialist(card, r) {
  add(card, 'small', '№ ' + r.id + ' · Локально · без LLM')
  add(card, 'h3', r.question)
  const result = r.special_result
  if (result.message) add(card, 'p', result.message)
  if (result.path) {
    add(card, 'strong', 'Цепочка отсылок')
    for (const [i, id] of result.path.entries()) {
      if (i)
        add(
          card,
          'small',
          '↓ ' +
            referenceLabel(result.edges[i - 1].source_id) +
            ' → ' +
            referenceLabel(result.edges[i - 1].target_id),
        )
      article(card, id)
    }
  }
  for (const e of r.evidence) {
    caption(card, sourceId(e.article, e.point), e.title)
    add(card, 'pre', e.article.startsWith('case:') ? e.original : cleanText(e.original))
  }
}
export function showActivity(card, r) {
  if (!r.activity) return
  const warning = {
    limit:
      'Выполнено раундов · ' +
      r.steps +
      '. Проверка может быть неполной. Лимит меняется в «Настройках».',
    repeated: 'Агент повторил запросы без изменений. Повторная попытка остановлена.',
  }[r.stop]
  if (warning) add(card, 'p', warning)
  const log = add(card, 'details')
  const count = r.activity.filter((x) => x.requested).reduce((n, x) => n + x.lines.length, 0)
  add(
    log,
    'summary',
    'Ход исследования · раундов ' + r.steps + ' · запросов модели к инструментам ' + count,
  )
  for (const step of r.activity) {
    const block = add(log, 'div')
    add(block, 'strong', step.label)
    add(block, 'small', ' · ' + (step.ms / 1000).toFixed(2) + ' с')
    for (const line of step.lines) add(log, 'div', line)
  }
}
