import { partHeading } from '../articles/parts.js'
import { add } from '../core/dom.js'
import { tool } from '../core/api.js'
import { run } from '../core/actions.js'
import { title } from '../articles/titles.js'
import { openArticle } from '../articles/reader.js'

function nodeName(node) {
  if (/:art-[^:]+:/.test(node.id)) {
    return partHeading(node.id, node.name || '') || 'Вводный текст'
  }
  if (node.name && node.name !== node.id) return node.name
  return node.level === 'art' ? title(node.id) : 'Без названия'
}

export function tree(root, nodes) {
  if (!nodes.length) add(root, 'p', 'Нет вложенных разделов')
  for (const n of nodes) {
    const group = add(root, 'div')
    group.className = 'branch'
    const name = nodeName(n)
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
