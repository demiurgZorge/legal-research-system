import { $, add } from '../core/dom.js'
import { post } from '../core/api.js'
import { run } from '../core/actions.js'
import { go } from './navigation.js'
import { syncControls } from '../jobs/controls.js'
import { caseDrafts } from './drafts.js'
import { refreshLinks } from './links.js'

let cases = []
export function updateCases(names) {
  if (JSON.stringify(names) !== JSON.stringify(cases)) drawCases(names)
}
function drawCases(names) {
  cases = names
  const root = $('cases')
  root.replaceChildren()
  const dialog = $('dialog').value
  for (const name of new Set([dialog, ...cases, 'default'])) {
    const b = add(root, 'button', name)
    if (name === dialog) b.className = 'current'
    b.onclick = () => switchCase(name)
  }
}
export function switchCase(name, section = 'chat', jobId) {
  const previous = $('dialog').value
  caseDrafts.save(previous, $('question').value, $('code').value)
  $('code').value = caseDrafts.codes.get(name) || ''
  $('dialog').value = name
  $('current').textContent = 'Дело · ' + name
  $('question').value = caseDrafts.questions.get(name) || ''
  $('materials').value = ''
  $('phrase').value = ''
  try {
    localStorage.setItem('legal.case', name)
  } catch {}
  drawCases(cases)
  refreshLinks()
  go(section, jobId)
  syncControls()
}
export function bindCases() {
  $('newCase').onsubmit = (e) => {
    e.preventDefault()
    const dialog = $('caseName').value
    run(
      async () => {
        const res = await post('cases/new', { dialog })
        $('caseName').value = ''
        switchCase(res.dialog)
      },
      false,
      e.submitter,
    )
  }
}
