import { partLabel } from './parts.js'
import { $, out, add } from '../core/dom.js'
import { page } from '../core/page.js'
import { tool } from '../core/api.js'
import { run, bind } from '../core/actions.js'
import { loadTitles, sourceName } from './titles.js'
import { article } from './reader.js'
import { inspectIndex } from './index-info.js'

async function search(model) {
  const code = $('code').value,
    query = $('query').value.trim()
  const rows =
    page.tab === 'find'
      ? (await tool('find_articles', { query, sources: code ? [code] : null, limit: 40 }))
          .articles || []
      : await tool(page.tab, { query, source_id: code, model })
  add(out, 'p', 'Результатов · ' + rows.length)
  if (model) add(out, 'p', 'Разовый поиск · ' + model)
  if (!rows.length && page.tab !== 'find') await inspectIndex(search)
  await loadTitles(rows.flatMap((row) => row.article_ids || [row.article_id || row.id]))
  for (const row of rows) {
    const card = add(out, 'article')
    if (row.concept) add(card, 'h3', row.concept)
    else article(card, row.article_id || row.id, row.article_title || row.title)
    const part = partLabel(row.point_id)
    if (part) add(card, 'strong', part)
    if (row.summary) add(card, 'p', row.summary)
    if (row.distance != null)
      add(
        card,
        'small',
        'Косинусное расстояние ' +
          row.distance.toFixed(4) +
          ' · ' +
          (page.info.sources[row.code_id] || sourceName(row.article_id)),
      )
    const links = add(card, 'div')
    for (const id of row.article_ids || []) article(links, id)
  }
}
export function bindSearch() {
  $('stats').onclick = () => run(() => inspectIndex(search))
  bind('lookup', search)
}
