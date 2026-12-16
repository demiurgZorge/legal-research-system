import { $, action, add } from '../core/dom.js'
import { page } from '../core/page.js'
import { post } from '../core/api.js'
import { run } from '../core/actions.js'
import { inventory } from './inventory.js'
import { inspector } from './inspector.js'
import { compare, questions, settings } from './forms.js'
import { runs, showRun } from './report.js'

const tabs = {
  inventory: 'Покрытие',
  article: 'Инспектор',
  compare: 'Сравнение',
  questions: 'Вопросы',
  runs: 'Запуски',
  settings: 'Параметры',
}
export function openLab(target) {
  const bar = $('labTabs'),
    root = $('labForm')
  bar.replaceChildren()
  for (const [key, label] of Object.entries(tabs)) {
    const button = action(bar, label, () => select(key))
    button.dataset.section = key
  }
  function select(key, param) {
    root.replaceChildren()
    for (const b of bar.children) b.classList.toggle('active', b.dataset.section === key)
    run(async () => {
      if (!page.info.connected && ['inventory', 'article', 'compare'].includes(key)) {
        add(root, 'p', 'Для работы с индексами включите corpus.enabled и перезапустите сервер.')
        return
      }
      if (key === 'inventory') return inventory(root, (id) => select('article', id))
      if (key === 'article') return inspector(root, param)
      const state = await post('lab/state')
      if (key === 'runs') {
        if (param) return showRun(param, state.fields)
        runs(root, state, () => select('runs'))
      } else ({ compare, questions, settings })[key](root, state)
    })
  }
  if (typeof target === 'number') select('runs', target)
  else select(target || 'inventory')
}
