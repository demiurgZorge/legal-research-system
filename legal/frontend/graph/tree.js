import { add } from '../core/dom.js'
import { tool } from '../core/api.js'
import { run } from '../core/actions.js'
import { title } from '../articles/titles.js'
import { openArticle } from '../articles/reader.js'

export function tree(root, nodes) {
  if (!nodes.length) add(root, 'p', 'Нет вложенных разделов')
  for (const n of nodes) {
    const group = add(root, 'div')
    group.className = 'branch'
    const name =
      n.name && n.name !== n.id ? n.name : n.level === 'art' ? title(n.id) : 'Без названия'
    const b = add(group, 'button', name)
    b.className = 'line'
    const nested = add(group, 'div')
    if (n.level === 'art') {
      b.onclick = () => openArticle(n.id, name)
      const expand = add(group, 'button', 'Пункты')
      expand.className = 'parts'
      group.insertBefore(expand, nested)
      expand.onclick = () => expandNode(nested, n.id)
    } else if (n.children?.length) {
      tree(nested, n.children)
      b.onclick = () => {
        nested.hidden = !nested.hidden
      }
    } else if (n.id.includes(':art-')) {
      const label = n.id.split(':').at(-1).split('-').slice(1).join('-')
      if (label && !name.includes(label)) b.textContent = name + ' ' + label
      b.onclick = () => openArticle(n.id)
    } else b.onclick = () => expandNode(nested, n.id)
  }
}
function expandNode(root, id) {
  if (root.childElementCount) {
    root.hidden = !root.hidden
    return
  }
  return run(async () => {
    const data = await tool('list_children', { node_id: id })
    tree(root, data.children || [])
  }, false)
}
