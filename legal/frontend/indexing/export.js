import { cleanText, sourceId } from '../articles/parts.js'
import { $, out, add } from '../core/dom.js'
import { post } from '../core/api.js'
import { loadTitles, caption } from '../articles/titles.js'
import { enqueue } from '../jobs/submit.js'

export async function samples(root, rows) {
  await loadTitles(rows.map((r) => r.article_id || r.node_id))
  for (const row of rows) {
    const id = sourceId(row.article_id || row.node_id, row.point_id)
    const item = add(root, 'article')
    caption(item, id, row.article_title)
    add(item, 'p', row.concept || row.summary)
    if (row.source_text) {
      const d = add(item, 'details')
      add(d, 'summary', 'Исходный текст')
      add(d, 'pre', cleanText(row.source_text))
    }
  }
}
export async function generate(jobId) {
  const data = await post('jobs/result', { id: jobId })
  const links = $('downloads')
  for (const a of links.children) URL.revokeObjectURL(a.href)
  links.replaceChildren()
  for (const [kind, csv] of Object.entries(data.files)) {
    const a = add(links, 'a', 'Скачать ' + kind + '.csv')
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
    a.download = kind + '.csv'
    add(out, 'h3', kind === 'concepts' ? 'Понятия' : 'Резюме')
    if (kind === 'concepts') add(out, 'p', data.rows[kind].map((r) => r.concept).join(' · '))
    else await samples(out, data.rows[kind])
  }
}
export function bindExport() {
  $('generate').onsubmit = (e) => {
    e.preventDefault()
    enqueue('extract', { preview: true, node_id: $('target').value.trim() })
  }
  $('study').onsubmit = (e) => {
    e.preventDefault()
    enqueue('study', Object.fromEntries(new FormData(e.target)))
  }
}
