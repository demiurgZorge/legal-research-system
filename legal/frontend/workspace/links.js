import { $, add } from '../core/dom.js'
import { rpc } from '../core/api.js'
import { go } from './navigation.js'
import { openReport } from '../chat/history.js'
import { downloadButton } from '../documents/download.js'
import { readCase } from '../documents/reader.js'

let linksVersion = 0
export async function refreshLinks() {
  const stamp = ++linksVersion
  const dialog = $('dialog').value
  for (const key of ['files', 'past', 'draftFiles']) $(key).replaceChildren()
  try {
    const links = await rpc('links', { dialog })
    if (stamp !== linksVersion) return
    for (const f of links.files) {
      add($('files'), 'button', f.name).onclick = () => {
        go('documents')
        readCase({ document_id: f.id })
      }
    }
    if (!links.files.length)
      add($('files'), 'button', 'Добавить документы').onclick = () => go('documents')
    for (const d of links.drafts) downloadButton($('draftFiles'), d, dialog)
    if (!links.drafts.length)
      add($('draftFiles'), 'small', 'Попросите агента подготовить TXT, Word, Excel или PDF.')
    for (const r of links.history)
      add($('past'), 'button', r.question).onclick = () => openReport(r.id)
    if (!links.history.length) add($('past'), 'small', 'Пока нет ответов')
  } catch (e) {
    if (stamp === linksVersion) $('past').textContent = e.message
  }
}
