import { $, action, add } from '../core/dom.js'
import { page } from '../core/page.js'
import { post } from '../core/api.js'
import { run } from '../core/actions.js'
import { plan } from './plan.js'
import { jobs } from './jobs.js'
import { prompts } from './prompts.js'
import { library } from './library.js'
const names = {
  plan: 'Генерация',
  jobs: 'Процессы',
  prompts: 'Промпты',
  library: 'Хранилище',
  legacy: 'Импорт / Экспорт',
}
let generation = 0
export function openGeneration(initial = 'plan') {
  let code = $('code').value
  const tabs = $('generationTabs'),
    root = $('generationForm')
  tabs.replaceChildren()
  for (const [key, name] of Object.entries(names))
    action(tabs, name, () => show(key)).dataset.panel = key
  function show(key, param) {
    const stamp = ++generation
    const current = () => generation === stamp && page.tab === 'csv'
    code = root.querySelector('[name=code]')?.value || code
    root.replaceChildren()
    for (const button of tabs.children)
      button.classList.toggle('active', button.dataset.panel === key)
    $('csvLegacy').hidden = key !== 'legacy'
    if (key === 'legacy') {
      page.change('csv')
      $('output').replaceChildren()
      $('status').textContent = ''
      return
    }
    run(async () => {
      const info = await post('generation/info')
      if (!current()) return
      add(root, 'small', 'Генерация · ' + info.model + ' / Эмбеддинги · ' + info.space)
      if (!info.writable)
        add(root, 'p', 'Запись в PostgreSQL выключена · corpus.allow_import = false')
      const result = { plan, jobs, prompts, library }[key](root, info, show, param, current)
      const field = root.querySelector('[name=code]')
      if (code && field) field.value = code
      return result
    })
  }
  show(initial)
}
