export const $ = (id) => document.getElementById(id)
export const out = $('output')
export function add(root, tag, text = '') {
  const n = document.createElement(tag)
  n.textContent = text
  root.append(n)
  return n
}
export function action(root, label, handler) {
  const btn = add(root, 'button', label)
  btn.type = 'button'
  btn.onclick = handler
  return btn
}
