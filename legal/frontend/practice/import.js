import { action, add, out } from '../core/dom.js'
import { post } from '../core/api.js'
import { run } from '../core/actions.js'
import { page } from '../core/page.js'
import { heading, position } from './cards.js'

export function download(name, data) {
  const a = document.createElement('a')
  const text = typeof data === 'string' ? data : JSON.stringify(data, null, 2)
  a.href = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }))
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 30000)
}

export async function importer(root) {
  add(
    root,
    'p',
    'Передайте модели один документ, инструкцию и схему. Сверьте цитаты и страницы перед сохранением.',
  )
  const files = await post('practice/templates')
  const links = add(root, 'div')
  links.className = 'row'
  for (const [name, label] of [
    ['practice-prompt.md', 'Инструкция модели'],
    ['practice.schema.json', 'Схема JSON'],
    ['practice-example.json', 'Пример по займам'],
  ]) {
    action(links, label, () => download(name, files[name]))
  }
  const form = add(root, 'form')
  form.className = 'row'
  const file = add(form, 'input')
  file.type = 'file'
  file.accept = '.json'
  file.required = true
  add(form, 'button', 'Проверить JSON')
  file.onchange = () => out.replaceChildren()
  form.onsubmit = (e) => {
    e.preventDefault()
    const chosen = file.files[0]

    run(
      async () => {
        let doc
        const stamp = page.version
        const raw = await chosen.text()
        if (!file.isConnected || file.files[0] !== chosen || stamp !== page.version) return
        try {
          doc = JSON.parse(raw)
        } catch (error) {
          throw Error('Некорректный JSON · ' + error.message)
        }
        const preview = await post('practice/preview', { document: doc })
        if (file.files[0] !== chosen) return
        const box = add(out, 'article')
        heading(box, doc)
        add(
          box,
          'small',
          doc.id +
            ' · позиций ' +
            doc.positions.length +
            ' · узлов графа ' +
            preview.nodes +
            ' · векторов ' +
            preview.vectors +
            ' · ' +
            preview.model,
        )
        if (preview.duplicate) add(box, 'p', 'Эта версия уже загружена.')
        else if (!page.info.writable)
          add(box, 'p', 'Для записи включите corpus.allow_import в настройках сервера.')
        else {
          const replacement = preview.previous
          if (replacement)
            add(box, 'p', 'Будут заменены все позиции документа «' + replacement.title + '».')
          const button = action(
            box,
            replacement ? 'Заменить документ' : 'Сохранить и создать эмбеддинги',
            () => {
              if (
                replacement &&
                !confirm('Заменить все позиции и векторы документа ' + doc.id + '?')
              )
                return
              run(
                async () => {
                  file.disabled = true
                  try {
                    await post('practice/import', { document: doc, token: preview.token })
                    button.replaceWith(
                      document.createTextNode('Документ сохранён и доступен для поиска.'),
                    )
                  } finally {
                    file.disabled = false
                  }
                },
                false,
                button,
              )
            },
          )
        }
        for (const p of doc.positions) position(box, p)
      },
      true,
      e.submitter,
    )
  }
}
