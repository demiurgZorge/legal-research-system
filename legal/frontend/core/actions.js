import { $, out } from './dom.js'
import { page } from './page.js'
import { Superseded } from './api.js'

export async function run(fn, clear = true, control = null) {
  if (control?.disabled) return
  if (control) control.disabled = true
  const stamp = clear ? ++page.version : page.version
  if (clear) out.replaceChildren()
  $('status').textContent = 'Выполняется запрос…'
  try {
    await fn()
    if (page.version === stamp) $('status').textContent = ''
  } catch (e) {
    if (page.version === stamp && !(e instanceof Superseded)) $('status').textContent = e.message
  } finally {
    if (control) control.disabled = false
  }
}
export function bind(id, fn) {
  $(id).onsubmit = (e) => {
    e.preventDefault()
    run(fn, true, e.submitter)
  }
}
