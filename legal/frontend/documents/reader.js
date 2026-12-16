import { $, out, add, action } from '../core/dom.js'
import { post } from '../core/api.js'
import { run } from '../core/actions.js'
import { go } from '../workspace/navigation.js'

export function caseRequest(action, data = {}) {
  const dialog = $('dialog').value
  if (!dialog.trim()) throw Error('Укажите дело')
  return post('case/' + action, { dialog, ...data })
}
export function readCase(params, offset = 0) {
  return run(async () => {
    const parts = await caseRequest('read', { ...params, offset })
    if (!parts.length) add(out, 'p', 'Фрагментов не найдено')
    for (const part of parts.slice(0, 20)) {
      const card = add(out, 'article')
      add(card, 'strong', part.name + ' · ' + part.label)
      add(card, 'small', ' № ' + part.num)
      add(card, 'pre', part.body)
      if (params.query)
        action(card, 'Читать в контексте', () =>
          readCase({ document_id: part.document_id, start: Math.max(1, part.num - 2) }),
        )
    }
    if (offset) action(out, 'Назад', () => readCase(params, offset - 20))
    if (parts.length > 20) action(out, 'Дальше', () => readCase(params, offset + 20))
    action(out, 'К оглавлению', () => go('documents'))
    $('output').scrollIntoView()
  })
}
