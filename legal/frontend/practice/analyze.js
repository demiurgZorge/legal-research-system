import { add, action } from '../core/dom.js'
import { page } from '../core/page.js'
import { run } from '../core/actions.js'
import { post } from '../core/api.js'
import { fileContent } from '../documents/upload.js'
import { enqueue } from '../jobs/submit.js'
import { download, previewDocument } from './import.js'
import { heading, position } from './cards.js'

export function analyzeForm(root) {
  const model = page.info.practice_model
  if (!model) {
    add(
      root,
      'p',
      'Задайте base_url и model в секции [llm5] файла config.toml и перезапустите сервер.',
    )
    return
  }
  add(
    root,
    'p',
    'Модель · ' +
      model +
      ' · профиль llm5. Выберите один обзор в PDF с текстом, Word или TXT в UTF-8 до 20 МиБ.',
  )
  const form = add(root, 'form')
  form.className = 'row'
  const file = add(form, 'input')
  file.type = 'file'
  file.accept = '.pdf,.docx,.doc,.txt'
  file.required = true
  const details = add(form, 'input')
  details.placeholder = 'Издание, номер, год (если нет в тексте)'
  details.maxLength = 500
  const button = add(form, 'button', 'Запустить разбор')
  button.disabled = true
  file.onchange = () => {
    button.disabled = !file.files.length
  }
  add(
    root,
    'p',
    'Ход разбора появится в очереди задач. Нажмите «Открыть результат», чтобы проверить карточки до записи в библиотеку.',
  )
  form.onsubmit = (e) => {
    e.preventDefault()
    const chosen = file.files[0]
    file.disabled = true
    run(
      async () => {
        if (chosen.size > 20 * 1024 ** 2) throw Error('Файл больше 20 МиБ')
        const content = await fileContent(chosen)
        if (!file.isConnected || chosen !== file.files[0]) return
        const job = await enqueue('practice/analyze', {
          name: chosen.name,
          content,
          details: details.value.trim(),
        })
        if (job) form.reset()
      },
      true,
      button,
    ).finally(() => {
      file.disabled = false
      button.disabled = !file.files.length
    })
  }
}

export async function openDraft(root, id) {
  const result = await post('jobs/result', { id })
  const doc = result.document
  add(
    root,
    'p',
    result.model +
      ' · частей ' +
      result.parts +
      ' · позиций ' +
      doc.positions.length +
      '. Проверьте реквизиты, выводы и выдержки по оригиналу. Для исправлений скачайте JSON и загрузите через «Импорт JSON».',
  )
  action(root, 'Скачать JSON', () => download(doc.id + '.json', doc))
  for (const message of result.warnings || []) add(root, 'p', message)
  heading(root, doc)
  const cards = add(root, 'div')
  for (const p of doc.positions) position(cards, p)
  const button = action(root, 'Проверить перед сохранением', () =>
    run(
      async () => {
        await previewDocument(doc)
        cards.hidden = true
      },
      true,
      button,
    ),
  )
  root.insertBefore(button, cards)
}
