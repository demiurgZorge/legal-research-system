import { $ } from '../core/dom.js'
import { page } from '../core/page.js'
import { rpc } from '../core/api.js'
import { drawPanel } from './panel.js'

class ContextMonitor {
  timer
  generation = 0

  start(job) {
    clearTimeout(this.timer)
    $('contextSteps').replaceChildren()
    $('contextStats').replaceChildren()
    $('contextHint').textContent = 'Загрузка…'
    this.read(++this.generation, page.version, $('dialog').value, job)
  }

  async read(generation, version, dialog, job) {
    // В одной вкладке можно выбрать другую задачу, не меняя версию страницы.
    const current = () =>
      page.tab === 'context' && generation === this.generation && page.version === version
    if (!current()) return
    try {
      const data = await rpc('context', { dialog, job })
      if (!current()) return
      const busy = drawPanel(data, dialog)
      if (busy)
        this.timer = setTimeout(() => this.read(generation, version, dialog, data.job), 1200)
    } catch (error) {
      if (current()) $('contextHint').textContent = error.message
    }
  }
}

const monitor = new ContextMonitor()
export function openContext(job = null) {
  $('contextJob').replaceChildren()
  monitor.start(job)
}
export function bindContext() {
  $('contextJob').onchange = () => monitor.start(Number($('contextJob').value))
}
