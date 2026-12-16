import { add } from '../core/dom.js'
import { codes, input } from '../lab/ui.js'
export function grid(root) {
  const box = add(root, 'div')
  box.className = 'generation-grid'
  return box
}
export function select(root, label, name, items) {
  const el = add(add(root, 'label', label), 'select')
  el.name = name
  for (const [id, text] of Object.entries(items)) el.add(new Option(text, id))
  return el
}
export function number(root, label, name, value, min, max) {
  const el = input(root, label, name, value, 'number')
  Object.assign(el, { min, max, required: true })
  return el
}
export function scope(root, testing = false) {
  const group = grid(root)
  codes(add(group, 'label', 'Кодекс'), false)
  select(group, 'Уровень результата', 'level', {
    art: 'Статья',
    p: 'Пункт',
    a: 'Абзац',
    sp: 'Подпункт',
    self: 'Сам указанный узел',
    ch: 'Глава · резюме',
    sec: 'Раздел · резюме',
    subsec: 'Подраздел · резюме',
  })
  input(group, 'Корень ветки · пусто для всего кодекса', 'root').placeholder =
    'gk:ch-1 или gk:art-1'
  number(group, 'Глубина · −1 вся ветка, 0 только узел', 'depth', -1, -1, 100)
  input(group, 'От статьи', 'first').placeholder = '1'
  input(group, 'До статьи', 'last').placeholder = '10'
  const flags = add(root, 'div')
  flags.className = 'row'
  for (const [key, label] of [
    ['parents', 'Добавить заголовки предков'],
    ['children', 'Учитывать поддерево для понятий'],
  ]) {
    const field = input(flags, label, key, 'yes', 'checkbox')
    field.checked = true
  }
  if (testing) number(group, 'Узлов для пробы', 'count', 1, 1, 20)
}
export function limits(root) {
  const group = grid(root)
  number(group, 'Понятий от', 'minimum', 0, 0, 150)
  number(group, 'Понятий до', 'maximum', 15, 1, 150)
  number(group, 'Слов в резюме от', 'short', 1, 1, 2000)
  number(group, 'Слов в резюме до', 'long', 40, 1, 2000)
}
export function versions(group, info, kind) {
  const field = select(group, info.methods[kind].label + ' · версия', kind, {})
  for (const p of info.prompts.filter((p) => p.kind === kind))
    field.add(new Option('№ ' + p.id + ' · ' + (p.note || p.created), p.id))
  return field
}
export function adjustFields(form, kind, embed = false) {
  const groups = {
    concepts: ['minimum', 'maximum', 'concepts'],
    summaries: ['short', 'long', 'summaries'],
  }
  for (const [key, names] of Object.entries(groups)) {
    const hide = embed || (kind !== 'both' && kind !== key)
    for (const name of names) {
      const input = form.elements.namedItem(name)
      if (!input) continue
      input.parentElement.hidden = hide
      input.disabled = hide
    }
  }
  form.elements.children.parentElement.hidden = kind === 'summaries'
}
export function options(form) {
  const data = {}
  for (const field of form.elements) {
    if (!field.name || (field.disabled && field.type === 'number')) continue
    data[field.name] =
      field.type === 'number'
        ? field.valueAsNumber
        : field.type === 'checkbox'
          ? field.checked
          : field.value.trim()
  }
  return data
}
