import { $, out, add } from '../core/dom.js'
import { post } from '../core/api.js'
import { run } from '../core/actions.js'

let initialLimits
function fillSettings(panel) {
  initialLimits = panel.defaults
  const root = $('fields')
  root.replaceChildren()
  let grouped = false
  for (const [name, field] of Object.entries(panel.fields)) {
    if (field.context && !grouped) {
      add(root, 'h2', 'Контекст и субагенты')
      add(
        root,
        'small',
        'Размер окна укажите по настройкам LM Studio. Резерв ответа и запас на шаблон вычитаются из него.',
      )
      grouped = true
    }
    const row = add(root, 'label')
    const text = add(row, 'span', field.title)
    add(text, 'small', field.help + ' От ' + field.low + ' до ' + field.high + '.')
    const input = add(row, 'input')
    Object.assign(input, {
      name,
      type: 'number',
      required: true,
      min: field.low,
      max: field.high,
      value: panel.values[name],
    })
  }
}
export function loadSettings() {
  $('fields').replaceChildren()
  run(async () => fillSettings(await post('settings')))
}
export function bindPreferences() {
  $('defaults').onclick = () => {
    for (const input of $('fields').querySelectorAll('input'))
      input.value = initialLimits[input.name]
    $('status').textContent = 'Нажмите «Сохранить настройки», чтобы применить исходные значения.'
  }
  $('preferences').onsubmit = (e) => {
    e.preventDefault()
    const values = Object.fromEntries([...new FormData(e.target)].map(([k, v]) => [k, Number(v)]))
    run(
      async () => {
        const panel = await post('settings', { values })
        fillSettings(panel)
        add(out, 'p', 'Настройки сохранены для новых задач.')
      },
      true,
      e.submitter,
    )
  }
}
