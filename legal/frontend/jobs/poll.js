import { $, add } from '../core/dom.js'
import { rpc } from '../core/api.js'
import { live } from './status.js'
import { queue } from './state.js'
import { syncControls } from './controls.js'
import { drawTask } from './card.js'

let actions
export function watch(handlers) {
  actions = { ...handlers, poll }
  tick()
}
export async function poll() {
  const stamp = ++queue.version
  try {
    const data = await rpc('jobs')
    if (stamp !== queue.version) return
    $('network').textContent = ''
    const changed = queue.completed(data.jobs)
    const snapshot = JSON.stringify(data)
    if (snapshot === queue.snapshot && !changed.length) return
    for (const j of changed) queue.submitted.delete(j.id)
    queue.snapshot = snapshot
    queue.jobs = data.jobs
    const { jobs } = queue
    actions.updateCases(data.cases)
    $('queueSize').textContent = 'Активных · ' + jobs.filter(live).length
    $('jobs').replaceChildren()
    if (!jobs.length) add($('jobs'), 'small', 'Здесь появятся этапы исследования и готовые ответы.')
    for (const job of jobs) drawTask(job, actions)
    syncControls()
    for (const job of changed)
      if (job.dialog === $('dialog').value && job.status === 'done') {
        actions.onDone(job)
      }
  } catch (e) {
    $('network').textContent = 'Очередь недоступна · ' + e.message
  }
}
async function tick() {
  await poll()
  setTimeout(tick, 1300)
}
