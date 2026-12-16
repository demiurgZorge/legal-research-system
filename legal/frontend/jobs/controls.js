import { $ } from '../core/dom.js'
import { queue } from './state.js'

export function syncControls() {
  const dialog = $('dialog').value
  const busy = (kind, doc) => queue.busy(dialog, kind, doc)
  document.querySelectorAll('[data-lab-run]').forEach((button) => (button.disabled = busy('lab')))
  $('submitAsk').disabled = busy('ask')
  $('submitAsk').textContent = busy('ask') ? 'Исследование идёт…' : 'Исследовать'
  $('brief').disabled = busy('case/brief')
  document
    .querySelectorAll('[data-study]')
    .forEach((b) => (b.disabled = busy('case/study', b.dataset.study)))
  for (const [form, kind] of [
    ['study', 'study'],
    ['generate', 'extract'],
  ]) {
    $(form).querySelector('button').disabled = busy(kind)
  }
}
