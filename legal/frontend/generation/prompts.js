import { add, action, out } from '../core/dom.js'
import { post } from '../core/api.js'
import { run } from '../core/actions.js'
import { input } from '../lab/ui.js'
import { adjustFields, select, versions, scope, limits, options, grid } from './fields.js'

export function prompts(root, info, show, initial) {
  const selector = select(
    root,
    'Метод',
    '',
    Object.fromEntries(Object.entries(info.methods).map(([k, v]) => [k, v.label])),
  )
  if (initial) selector.value = initial
  const editor = add(root, 'div')
  function render() {
    const code = editor.querySelector('[name=code]')?.value
    editor.replaceChildren()
    const kind = selector.value
    const version = versions(editor, info, kind)
    const system = input(editor, 'Системная инструкция', '', '', 'textarea')
    const template = input(editor, 'Шаблон данных', '', '', 'textarea')
    const note = input(editor, 'Комментарий новой версии', '')
    function load() {
      const current = info.prompts.find((p) => p.id === Number(version.value))
      system.value = current.system
      template.value = current.template
      note.value = ''
      out.replaceChildren()
    }
    load()
    version.onchange = load
    add(editor, 'small', 'Переменные · ' + info.variables.map((v) => '{{' + v + '}}').join(' · '))
    add(editor, 'p', 'Обязательный JSON · ' + info.methods[kind].schema)
    const draft = () => ({ kind, system: system.value, template: template.value, note: note.value })
    const save = action(editor, 'Сохранить новую версию', () =>
      run(
        async () => {
          await post('generation/save', draft())
          show('prompts', kind)
        },
        true,
        save,
      ),
    )
    add(editor, 'small', 'Сохранённая версия будет выбрана по умолчанию в новых планах.')
    const form = add(editor, 'form')
    add(form, 'h3', 'Сравнить выбранную версию и редакцию без записи')
    scope(form, true)
    if (code) form.elements.code.value = code
    limits(form)
    adjustFields(form, kind)
    add(form, 'button', 'Испытать')
    form.onsubmit = (e) => {
      e.preventDefault()
      const snapshot = JSON.stringify([draft(), options(form), version.value])
      const opts = options(form)
      const count = opts.count
      delete opts.count
      run(
        async () => {
          const results = await post('generation/test', {
            options: { ...opts, kind, versions: { [kind]: Number(version.value) } },
            prompt: draft(),
            count,
          })
          if (
            !form.isConnected ||
            snapshot !== JSON.stringify([draft(), options(form), version.value])
          )
            return
          for (const r of results) {
            add(out, 'h3', r.unit.node + ' · ' + r.unit.title)
            const columns = grid(out)
            for (const [label, text] of [
              ['Исходный текст', r.unit.text],
              ['Версия из базы', r.old.join('\n')],
              ['Редакция', r.new.join('\n')],
            ]) {
              const pane = add(columns, 'article')
              add(pane, 'strong', label)
              add(pane, 'pre', text || 'Нет понятий')
            }
          }
        },
        true,
        e.submitter,
      )
    }
  }
  selector.onchange = render
  render()
}
