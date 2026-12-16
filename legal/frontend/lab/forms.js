import { add, action, out } from '../core/dom.js'
import { run } from '../core/actions.js'
import { post } from '../core/api.js'
import { enqueue } from '../jobs/submit.js'
import { syncControls } from '../jobs/controls.js'
import { input, codes } from './ui.js'

function launch(button, plan) {
  button.dataset.labRun = ''
  button.onclick = () => enqueue('lab', plan)
  syncControls()
}
export function compare(root, state) {
  const form = add(root, 'form')
  const scope = codes(form)
  const query = input(form, 'Вопрос или поисковая фраза', 'query', '', 'textarea')
  query.required = true
  const button = add(form, 'button', 'Сравнить поиск')
  button.dataset.labRun = ''
  syncControls()
  form.onsubmit = (e) => {
    e.preventDefault()
    if (!button.disabled && query.value.trim())
      enqueue('lab', { query: query.value.trim(), code: scope.value })
  }
  add(
    root,
    'p',
    'Оценка первых ' +
      state.settings.k +
      ' статей · ' +
      (state.settings.review
        ? 'обзор LLM до ' + state.settings.review + ' резюме'
        : 'обзор LLM выключен'),
  )
  add(
    root,
    'small',
    'Задача появится справа. Выберите «Открыть результат» или перейдите в «Запуски».',
  )
}

export function settings(root, state) {
  add(root, 'p', 'Параметры применяются к новым экспериментам. У диалога свои настройки.')
  const form = add(root, 'form')
  const grid = add(form, 'div')
  grid.className = 'lab-fields'
  for (const [key, [label, min, max, , step]] of Object.entries(state.fields)) {
    const field = input(grid, label, key, state.settings[key], 'number')
    Object.assign(field, { min, max, step, required: true })
  }
  add(form, 'button', 'Сохранить параметры')
  action(form, 'Исходные значения', () => {
    for (const [key, spec] of Object.entries(state.fields))
      form.elements.namedItem(key).value = spec[3]
  })
  form.onsubmit = (e) => {
    e.preventDefault()
    const values = Object.fromEntries([...new FormData(form)].map(([k, v]) => [k, Number(v)]))
    run(
      async () => {
        await post('lab/settings', { settings: values })
        add(out, 'p', 'Параметры сохранены.')
      },
      true,
      e.submitter,
    )
  }
}

export function questions(root, state) {
  const list = add(root, 'div')
  const editor = add(root, 'div')
  function edit(item = {}) {
    editor.replaceChildren()
    add(editor, 'h3', item.id ? 'Вопрос № ' + item.id : 'Новый вопрос')
    const form = add(editor, 'form')
    const code = codes(form)
    code.value = item.code || ''
    input(form, 'Вопрос', 'query', item.query, 'textarea').required = true
    for (const [key, label] of [
      ['required', 'Обязательные статьи'],
      ['optional', 'Дополнительные'],
      ['excluded', 'Нерелевантные'],
    ]) {
      const field = input(form, label, key, item[key]?.join(', '))
      field.placeholder = 'gk:art-366, gk:art-311'
      field.required = key === 'required'
    }
    input(form, 'Комментарий юриста', 'note', item.note)
    add(form, 'button', 'Сохранить вопрос')
    action(form, 'Очистить', () => edit())
    form.onsubmit = (e) => {
      e.preventDefault()
      const data = Object.fromEntries(new FormData(form))
      for (const key of ['required', 'optional', 'excluded'])
        data[key] = data[key].split(/[,;\s]+/).filter(Boolean)
      run(
        async () => {
          const items = await post('lab/question', { ...data, id: item.id })
          draw(items)
          edit()
          add(out, 'p', 'Вопрос сохранён.')
        },
        true,
        e.submitter,
      )
    }
  }
  function draw(items) {
    list.replaceChildren()
    add(list, 'h3', 'Контрольные вопросы · ' + items.length)
    if (items.length) launch(action(list, 'Проверить все вопросы'), { batch: true })
    for (const item of items) {
      const line = add(list, 'div')
      action(line, item.id + ' · ' + item.query, () => edit(item))
      launch(action(line, 'Проверить'), item)
    }
  }
  draw(state.questions)
  edit()
}
