import { add } from '../core/dom.js'
import { rpc } from '../core/api.js'

const sectionNames = {
  system: 'Инструкция',
  question: 'Вопрос',
  history: 'История дела',
  qualification: 'Разбор',
  codes: 'Кодексы',
  selected: 'Выбранные статьи',
  candidates: 'Кандидаты',
  menu: 'Обзор статей',
  case_outline: 'Оглавление дела',
  excerpts: 'Выдержки',
  memory: 'Сводка действий',
  tools: 'Схемы инструментов',
  turns: 'Вызовы и результаты',
  format: 'Служебный формат',
  fragments: 'Источники',
  research_note: 'Заметка агента',
  stop: 'Завершение',
  materials: 'Материалы',
  input: 'Параметры',
  result: 'Результат',
  text: 'Текст',
  title: 'Заголовок',
}
export function drawStep(index, s, dialog, job) {
  const card = document.createElement('article')
  card.id = 'snapshot-' + s.id
  card.dataset.status = s.status
  const row = add(card, 'div')
  row.className = 'row'
  add(row, 'strong', index + 1 + ' · ' + s.label)
  add(
    row,
    'small',
    s.status === 'running'
      ? 'В работе'
      : s.status === 'failed'
        ? 'Ошибка'
        : (s.ms / 1000).toFixed(2) + ' с',
  )
  if (s.local) add(card, 'small', 'Локально · 0 токенов модели')
  else drawBudget(card, s)
  drawDetails(card, s, dialog, job)
  return card
}
function drawBudget(card, s) {
  const available = s.window - s.reserve - s.margin
  const actual = s.prompt_tokens
  const amount = actual ?? s.estimate
  add(
    card,
    'p',
    (actual != null ? 'Вход ' + actual + ' · оценка ' + s.estimate : 'Оценка входа ' + s.estimate) +
      ' / ' +
      available +
      ' токенов · ' +
      s.counter +
      (s.completion_tokens != null ? ' · ответ ' + s.completion_tokens : ''),
  )
  const bar = add(card, 'progress')
  bar.max = available
  bar.value = amount
  if (amount > available) add(card, 'strong', ' Превышен бюджет входа')
  if (s.before !== s.estimate) add(card, 'small', 'До сокращения · ' + s.before)
  const parts = add(card, 'div')
  parts.className = 'budget-parts'
  for (const [key, count] of Object.entries(s.parts).sort((a, b) => b[1] - a[1])) {
    if (count) add(parts, 'span', (sectionNames[key] || key) + ' ≈ ' + count)
  }
  for (const cut of s.cuts) add(card, 'small', cut)
}
function drawDetails(card, s, dialog, job) {
  const details = add(card, 'details')
  add(details, 'summary', s.local ? 'Данные шага' : 'Что вошло в контекст')
  details.ontoggle = async () => {
    if (!details.open || details.dataset.loaded) return
    details.dataset.loaded = '1'
    const box = add(details, 'div', 'Загрузка…')
    try {
      const data = await rpc('context', { dialog, job, step: s.id })
      box.textContent = ''
      for (const [key, value] of Object.entries(data)) {
        if (value == null || value === '' || (Array.isArray(value) && !value.length)) continue
        const block = add(box, 'details')
        add(block, 'summary', sectionNames[key] || key)
        add(block, 'pre', typeof value === 'string' ? value : JSON.stringify(value, null, 2))
      }
    } catch (e) {
      box.textContent = e.message
      delete details.dataset.loaded
    }
  }
}
