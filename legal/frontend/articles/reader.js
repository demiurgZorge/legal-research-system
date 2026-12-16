import { cleanText } from './parts.js'
import { $, add } from '../core/dom.js'
import { tool } from '../core/api.js'
import { run } from '../core/actions.js'
import { title, loadTitles, identity } from './titles.js'

export function openArticle(id, hint) {
  return run(async () => {
    const data = await tool('get_text', { node_id: id })
    if (!data.text) throw Error('Текст не найден')
    await loadTitles([id])
    const reader = $('reader')
    reader.querySelector('h2').textContent = title(id, hint)
    reader.querySelector('small').textContent = identity(id)
    reader.querySelector('pre').textContent = cleanText(data.text)
    reader.showModal()
    reader.scrollTop = 0
  }, false)
}
export function article(root, id, hint, showId = true) {
  const b = add(root, 'button', title(id, hint))
  b.className = 'article-link'
  if (showId) add(b, 'small', id)
  b.onclick = () => openArticle(id, hint)
}
