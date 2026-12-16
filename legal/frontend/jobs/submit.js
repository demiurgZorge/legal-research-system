import { $ } from '../core/dom.js'
import { rpc } from '../core/api.js'
import { queue } from './state.js'
import { syncControls } from './controls.js'
import { caseDrafts } from '../workspace/drafts.js'
import { poll } from './poll.js'

export async function enqueue(kind, data) {
  const dialog = $('dialog').value
  const id = queue.key(dialog, kind, data.document_id)
  if (queue.sending.has(id)) return
  queue.sending.add(id)
  syncControls()
  try {
    const result = await rpc('jobs/start', {
      kind,
      input: { ...data, dialog },
      token: crypto.randomUUID(),
    })
    if (!result.duplicate) queue.submitted.add(result.id)
    if (dialog === $('dialog').value) {
      if (!result.duplicate && kind === 'ask' && $('question').value === data.question)
        $('question').value = ''
      if (result.duplicate) $('status').textContent = 'Такая задача уже запущена.'
    } else if (!result.duplicate && kind === 'ask') caseDrafts.clearSent(dialog, data.question)
    await poll()
    return result
  } catch (error) {
    $('network').textContent = error.message
  } finally {
    queue.sending.delete(id)
    syncControls()
  }
}
