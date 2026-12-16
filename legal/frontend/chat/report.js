import { cleanText, sourceId } from '../articles/parts.js'
import { $, out, add } from '../core/dom.js'
import { page } from '../core/page.js'
import { title, loadTitles, sourceName } from '../articles/titles.js'
import { showActivity, showSpecialist } from './activity.js'
import { draftLinks, downloadButton } from '../documents/download.js'

export function reportTitles(reports) {
  return loadTitles(
    reports.flatMap((r) =>
      [...r.evidence, ...r.candidates].filter((x) => !x.practice).map((x) => x.article).concat(r.special_result?.path || []),
    ),
  )
}
export function showReport(r) {
  if (out.querySelector?.('[data-report="' + r.id + '"]')) return
  const card = add(out, 'article')
  card.setAttribute?.('data-report', r.id)
  if (r.status === 'specialist') {
    showSpecialist(card, r)
    return
  }
  if (r.status === 'blank_file') {
    add(card, 'small', '№ ' + r.id + ' · Создан пустой файл')
    add(card, 'h3', r.question)
    for (const file of r.drafts) downloadButton(card, file, $('dialog').value)
    return
  }
  add(
    card,
    'small',
    '№ ' +
      r.id +
      ' · ' +
      (page.info.sources[r.code] || 'Все кодексы') +
      ' · Кандидатов ' +
      r.candidates.length,
  )
  add(card, 'h3', r.question)
  for (const c of r.claims) add(card, 'p', c.text + ' [' + c.sources.join(', ') + ']')
  if (r.drafts?.length) draftLinks(card, r.drafts)
  if (!r.claims.length && !r.drafts?.length) add(card, 'p', 'Нет подтверждённых выводов.')
  for (const u of r.unknowns || []) add(card, 'p', 'Уточнить · ' + u)
  r.evidence.forEach((e, i) => {
    const d = add(card, 'details')
    if (e.practice) {
      add(d, 'summary', '[' + (i + 1) + '] Судебная практика · ' + e.title)
      add(d, 'small', 'Выдержка из загруженной карточки · проверьте применимость редакции')
      add(d, 'pre', e.original)
      return
    }
    const hint = e.title || r.candidates.find((h) => h.article === e.article)?.title
    add(d, 'summary', '[' + (i + 1) + '] ' + title(sourceId(e.article, e.point), hint))
    if (!e.article.startsWith('case:'))
      add(
        d,
        'small',
        [sourceName(e.article), e.article, e.point !== e.article ? e.point : '']
          .filter(Boolean)
          .join(' · '),
      )
    add(d, 'pre', e.article.startsWith('case:') ? e.original : cleanText(e.original))
  })
  showActivity(card, r)
  const d = add(card, 'details')
  add(d, 'summary', 'Поисковые фразы и отбор')
  for (const q of r.queries) add(d, 'div', q)
  for (const h of r.candidates) {
    const row = add(d, 'p')
    if (r.selected.includes(h.article)) add(row, 'strong', 'Выбрано · ')
    add(row, 'span', title(h.article, h.title))
    if (h.summary) add(row, 'div', h.summary)
  }
}
