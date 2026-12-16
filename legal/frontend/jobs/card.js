import { $, add } from '../core/dom.js'
import { rpc } from '../core/api.js'
import { states, live } from './status.js'

export function drawTask(job, actions) {
  const card = add($('jobs'), 'div')
  card.className = 'job ' + job.status
  const ended = { limit: 'Завершено по лимиту', repeated: 'Остановлено при повторе' }
  const label = (job.status === 'done' && ended[job.stop]) || states[job.status]
  add(card, 'small', label + ' · ' + job.dialog).className = 'state'
  const jump = add(card, 'button', job.title)
  jump.className = 'jump'
  jump.onclick = () => actions.openTask(job)
  const inspect = add(card, 'button', 'Контекст')
  inspect.className = 'inspect-context'
  inspect.onclick = () => {
    actions.inspect(job)
  }
  const p = job.progress
  if (live(job)) {
    if (job.stage) add(card, 'span', job.stage)
    if (job.status === 'stopping') add(card, 'small', 'Дожидаемся ответа сервиса.')
    if (p.round) add(card, 'small', 'Раунд ' + p.round + ' из ' + job.rounds)
    if (p.candidates != null)
      add(card, 'small', 'Кандидатов ' + p.candidates + ' · источников ' + (p.count || 0))
    if (p.tool && job.stage === 'Инструменты') add(card, 'small', p.tool)
    if (p.actions?.length) add(card, 'small', p.actions.join(' · '))
    for (const title of p.sources || []) add(card, 'small', title)
    if (['queued', 'running'].includes(job.status)) {
      const stop = add(card, 'button', job.status === 'queued' ? 'Снять с очереди' : 'Остановить')
      stop.className = 'stop'
      stop.onclick = async () => {
        stop.disabled = true
        try {
          await rpc('jobs/cancel', { id: job.id })
          await actions.poll()
        } catch (e) {
          stop.disabled = false
          $('network').textContent = e.message
        }
      }
    }
  } else if (job.error) add(card, 'small', job.error)
  else if (job.status === 'done') {
    if (job.stop === 'limit') add(card, 'small', 'Достигнут лимит раундов · ' + job.rounds)
    const result = add(card, 'button', job.kind === 'extract' ? 'Открыть CSV' : 'Открыть результат')
    result.className = 'stop'
    result.onclick = jump.onclick
  }
}
