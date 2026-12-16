import { $, out, add } from '../core/dom.js'
import { page } from '../core/page.js'
import { tool } from '../core/api.js'
import { run } from '../core/actions.js'

export async function inspectIndex(search) {
  const code = $('code').value
  const data = await tool('index_info', { kind: page.tab, source_id: code })
  const card = add(out, 'article')
  add(card, 'h3', data.message)
  add(card, 'p', [data.db, data.schema, data.table].filter(Boolean).join(' · '))
  add(
    card,
    'p',
    'Всего ' +
      data.total +
      ' → по кодексам ' +
      data.scoped +
      ' → по метке ' +
      data.configured +
      ' · ' +
      data.matching,
  )
  if (data.legacy_count != null)
    add(card, 'p', 'В отдельной старой таблице gk_concepts · ' + data.legacy_count)
  const listed = new Set()
  for (const r of data.groups) {
    add(card, 'div', [r.code, r.model, r.dim + ' измерений', r.n + ' записей'].join(' · '))
    if (!r.model || r.model === data.configured || listed.has(r.model) || (code && r.code !== code))
      continue
    listed.add(r.model)
    const b = add(card, 'button', 'Попробовать ' + r.model)
    b.onclick = () => {
      if (!$('query').reportValidity()) return
      if (
        confirm(
          'Использовать эту метку только для текущего поиска? Подтвердите, что индекс создан той же моделью. Одинаковой размерности недостаточно.',
        )
      )
        run(() => search(r.model))
    }
  }
}
