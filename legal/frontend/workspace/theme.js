import { $ } from '../core/dom.js'

function applyTheme(value) {
  document.documentElement.dataset.theme = value
}
export function bindTheme() {
  const themePicker = $('theme')
  try {
    const saved = localStorage.getItem('legal.theme')
    if (Array.from(themePicker.options).some((o) => o.value === saved)) themePicker.value = saved
  } catch {}
  applyTheme(themePicker.value)
  themePicker.onchange = () => {
    applyTheme(themePicker.value)
    try {
      localStorage.setItem('legal.theme', themePicker.value)
    } catch {}
  }
}
