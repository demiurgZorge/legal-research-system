import { $, add } from '../core/dom.js'

import { drawStep } from './step.js'
import { states, live } from '../jobs/status.js'

export function drawPanel(data, dialog) {
  const job = data.job
  const select = $('contextJob')
  if (!select.options.length) {
    for (const task of data.tasks)
      select.add(new Option('№ ' + task.id + ' · ' + task.title, task.id))
    select.value = job
  }
  const active = data.tasks.find((j) => j.id === job)
  const busy = active && live(active)
  $('contextHint').textContent = active
    ? states[active.status] + ' · ' + active.title
    : 'У этого дела пока нет задач.'

  showStats(data.steps, busy)
  updateSteps(data.steps, dialog, job)
  return busy
}
function showStats(steps, busy) {
  const stats = $('contextStats')
  stats.replaceChildren()
  if (!steps.length) add(stats, 'p', busy ? 'Ожидание первого шага…' : 'Нет записей мониторинга.')
  else {
    const calls = steps.filter((s) => !s.local)
    add(
      stats,
      'strong',
      'Запросов к LLM · ' +
        calls.length +
        '   /   локальных шагов · ' +
        (steps.length - calls.length),
    )
    if (calls.length) {
      const last = calls.at(-1)
      add(
        stats,
        'small',
        'Окно ' +
          last.window +
          ' · резерв ответа ' +
          last.reserve +
          ' · запас ' +
          last.margin +
          '. До ответа показана оценка. Фактический расход доступен при наличии usage.',
      )
    }
  }
}
function updateSteps(steps, dialog, job) {
  const root = $('contextSteps')
  for (const [i, s] of steps.entries()) {
    const existing = document.getElementById('snapshot-' + s.id)
    if (existing?.dataset.status === s.status) continue
    const card = drawStep(i, s, dialog, job)
    if (existing) existing.replaceWith(card)
    else root.prepend(card)
  }
}
