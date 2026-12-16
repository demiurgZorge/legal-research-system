import { cleanText, isPartName, partHeading, partLabel } from '../articles/parts.js'
import { $, out, add } from '../core/dom.js'
import { tool } from '../core/api.js'
import { bind } from '../core/actions.js'
import { loadTitles, caption } from '../articles/titles.js'
import { article } from '../articles/reader.js'
import { renderAppendix } from './appendix.js'
import { tree } from './tree.js'

export async function renderGraph(data) {
  if (data.status !== 'ok') {
    add(out, 'p', data.message || 'Ничего не найдено')
    return
  }
  if (data.toc || data.children) {
    tree(out, data.toc || data.children)
    if (data.unlinked?.length) {
      add(out, 'h3', 'Другие разделы')
      tree(out, data.unlinked)
    }
  } else if (data.node) {
    const n = data.node
    const path = Array.isArray(n.path) ? n.path : []
    path
      .filter((s) => s !== n.name && !isPartName(s) && !/^[a-z]+:[a-z]+-/.test(s))
      .forEach((s, i) => {
        add(out, 'div', s).style.paddingLeft = i + 'em'
      })
    if (n.name && n.name !== n.id && n.level !== 'art' && !isPartName(n.name)) {
      const label = partLabel(n.id)
      const heading = label ? partHeading(n.id, n.name) : n.name
      if (heading !== label) add(out, 'h3', heading)
    }
    if (n.id.includes(':art-')) {
      await loadTitles([n.id])
      article(out, n.id, n.level === 'art' ? n.name : undefined, false)
    }
  } else if (data.references) {
    const ids = data.references.map((r) => r.target_id)
    if (!ids.length) add(out, 'p', 'Ссылок нет')
    await loadTitles(ids)
    for (const id of ids) article(out, id, undefined, false)
  } else if (data.text) {
    await loadTitles([data.node_id])
    caption(out, data.node_id)
    add(out, 'pre', cleanText(data.text))
  } else renderAppendix(data)
}
async function inspect() {
  const name = $('tool').value,
    id = $('node').value.trim(),
    code = $('code').value
  let args = { node_id: id }
  if (name === 'get_toc' || (name === 'list_children' && !id)) {
    if (!code) throw Error('Выберите один кодекс')
    args = { source_id: code }
  } else if (name === 'get_appendix_tables') args = { appendix_number: id }
  else if (name === 'get_appendix_table') args = { table_id: Number(id) }
  else if (name === 'search_appendix_rows') args = { appendix_number: id, query: $('term').value }
  await renderGraph(await tool(name, args))
}
export function bindGraph() {
  bind('inspect', inspect)
  $('tool').onchange = () => {
    $('term').hidden = $('tool').value !== 'search_appendix_rows'
  }
}
