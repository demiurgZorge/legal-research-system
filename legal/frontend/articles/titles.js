import { partLabel } from './parts.js'
import { out, add } from '../core/dom.js'
import { page } from '../core/page.js'
import { post, Superseded } from '../core/api.js'

export const titles = new Map()
const articleKey = (id) => id.split(':').slice(0, 2).join(':')
export const sourceName = (id = '') => page.info?.sources[id.split(':')[0]] || ''
export function title(id, hint) {
  const key = articleKey(id)
  const fallback = key.includes(':art-') ? 'Статья ' + key.split(':art-').pop() : 'Документ'
  const name = titles.get(key) || (hint && hint !== id && hint !== key ? hint : fallback)
  return [name, partLabel(id)].filter(Boolean).join(' · ')
}
export async function loadTitles(ids) {
  const keys = [...new Set(ids.filter((id) => id?.includes(':art-')).map(articleKey))].filter(
    (k) => !titles.has(k),
  )
  if (!keys.length || !page.info?.connected) return
  try {
    const rows = await post('titles', { ids: keys })
    for (const [id, name] of Object.entries(rows)) titles.set(id, name)
  } catch (error) {
    if (error instanceof Superseded) throw error
    add(
      out,
      'small',
      'Не удалось получить заголовки из графа. Показаны доступные названия и номера.',
    )
  }
}
export function identity(id) {
  const key = articleKey(id)
  return [sourceName(id), key, key === id ? '' : id].filter(Boolean).join(' · ')
}
export function caption(root, id, hint, tag = 'h3') {
  add(root, tag, title(id, hint))
  add(root, 'small', identity(id))
}
