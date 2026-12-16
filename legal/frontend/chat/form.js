import { $, out, add } from '../core/dom.js'
import { post } from '../core/api.js'
import { run } from '../core/actions.js'
import { historyView } from './history.js'
import { enqueue } from '../jobs/submit.js'

export function bindChat() {
  $('history').onclick = historyView
  $('ask').onsubmit = (e) => {
    e.preventDefault()
    if (!$('submitAsk').disabled)
      enqueue('ask', { question: $('question').value, code: $('code').value })
  }
  $('probe').onclick = () =>
    run(async () => {
      const r = await post('check-embedding')
      add(out, 'p', 'Сервис эмбеддингов ответил. Размерность вектора · ' + r.dimension)
    }, false)
}
