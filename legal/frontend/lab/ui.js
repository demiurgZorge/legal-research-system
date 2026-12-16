import { $, add, action } from '../core/dom.js'
import { page } from '../core/page.js'
export const percent = (n) => (n == null ? '—' : (100 * n).toFixed(1) + ' %')
export function table(root, headers) {
  const wrap = add(root, 'div')
  wrap.className = 'lab-scroll'
  const grid = add(wrap, 'table')
  const head = add(add(grid, 'thead'), 'tr')
  for (const label of headers) add(head, 'th', label)
  return add(grid, 'tbody')
}
export function row(body, values) {
  const line = add(body, 'tr')
  return values.map((value) => add(line, 'td', value))
}
export function input(root, label, name, value = '', type = 'text') {
  const box = add(root, 'label', label)
  const field = add(box, type === 'textarea' ? 'textarea' : 'input')
  if (type !== 'textarea') field.type = type
  field.name = name
  field.value = value
  return field
}
export function codes(root, all = true) {
  const select = add(root, 'select')
  select.setAttribute('aria-label', 'Область поиска')
  if (all) select.add(new Option('Все кодексы', ''))
  for (const [key, name] of Object.entries(page.info.sources)) select.add(new Option(name, key))
  select.name = 'code'
  if ($('code').value) select.value = $('code').value
  return select
}
export function fold(root, label) {
  const details = add(root, 'details')
  add(details, 'summary', label)
  return details
}
export function pages(root, items, draw, size = 30) {
  let offset = 0
  function more() {
    for (const item of items.slice(offset, offset + size)) draw(item)
    offset += size
    if (offset < items.length) {
      const next = action(root, 'Ещё · осталось ' + (items.length - offset), () => {
        next.remove()
        more()
      })
    }
  }
  more()
}
