// Номер берём из адреса узла. Порядок выдачи может отличаться от нумерации статьи.
const kinds = new Map([
  ['p', 'Пункт'],
  ['sp', 'Подпункт'],
  ['subp', 'Подпункт'],
  ['a', 'Абзац'],
  ['abz', 'Абзац'],
  ['part', 'Часть'],
])

export function partLabel(id) {
  if (!/^[a-z]+:art-[^:]+:/.test(id)) return ''
  const labels = []
  let hasPoint = false
  for (const segment of id.split(':').slice(2)) {
    const match = /^([a-z]+)-(.+)$/.exec(segment)
    if (!match) continue
    const [, kind, number] = match
    // В исходном парсере p-0 используется для вводного текста без номера.
    if (kind === 'p' && number === '0') continue
    const name = kind === 'p' && hasPoint ? 'Подпункт' : kinds.get(kind)
    labels.push((name || 'Фрагмент') + ' ' + number)
    if (kind === 'p') hasPoint = true
  }
  return labels.join(' · ')
}

export function isPartName(name) {
  return /^(?:abz|a|p|sp|subp|part|абзац|пункт|подпункт|часть)$/i.test(name)
}

export function partHeading(id, name = '') {
  const label = partLabel(id)
  const hint = name.trim()
  if (!/^[a-z]+:art-[^:]+:/.test(id)) return hint === id ? '' : hint
  if (!hint || hint === id || isPartName(hint) || /^\d[\d.^)]*$/.test(hint)) return label
  if (!label || hint === label) return hint
  const description = hint.replace(/^(?:абзац|пункт|подпункт|часть|abz)\s+\d[\d.^)]*\s*/i, '')
  return description ? label + ' · ' + description : label
}

export function cleanText(text) {
  return text
    .replace(/^([^\r\n]*?)\[id:\s*([a-z]+:art-[^\s\]]+)\][ \t]*$/gm, (_, name, id) =>
      partHeading(id, name),
    )
    .trim()
}

// В отчётах номер фрагмента хранится отдельно от адреса статьи.
export function sourceId(article, point) {
  return typeof point === 'string' && point.startsWith(article + ':') && partLabel(point)
    ? point
    : article
}

export function referenceLabel(id) {
  const label = partLabel(id)
  return label ? id.split(':').slice(0, 2).join(':') + ' · ' + label : id
}
