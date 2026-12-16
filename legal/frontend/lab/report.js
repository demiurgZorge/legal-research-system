import { add, action, out } from '../core/dom.js'
import { post } from '../core/api.js'
import { run } from '../core/actions.js'
import { openArticle } from '../articles/reader.js'
import { states } from '../jobs/status.js'
import { table, row, percent, fold, pages } from './ui.js'

const labels = {
  title: 'Заголовки',
  concept: 'Понятия',
  summary: 'Резюме',
  related: 'Связи',
  combined: 'Сводный',
  review: 'LLM',
}

function metrics(root, values) {
  const aggregate = Object.values(values).some((m) => m.count != null)
  const body = table(root, [
    'Метод',
    'Полнота',
    'Точность',
    aggregate ? 'Вопросов' : 'Пропуски / явные ошибки',
  ])
  for (const [key, m] of Object.entries(values)) {
    const note =
      m.count != null
        ? m.count
        : [m.missing.join(', ') || '—', m.errors.join(', ') || '—'].join(' / ')
    row(body, [labels[key], percent(m.recall), percent(m.precision), note])
  }
}

function reasons(cell, data, id) {
  const { concept, summary, related } = data.details
  const items = []
  for (const hit of [concept[id], summary[id]])
    if (hit) items.push([hit.point, hit.text, hit.distance.toFixed(4)].filter(Boolean).join(' · '))
  if (related[id]) items.push('Переход ' + related[id].depth + ' · ' + related[id].via.join(', '))
  if (items.length) {
    const box = fold(cell, 'Почему найдено')
    for (const text of items) add(box, 'p', text)
  }
}

function result(root, data) {
  const q = data.question
  if (data.error) {
    add(root, 'p', 'Ошибка · ' + data.error)
    return
  }
  const u = data.usage
  const stats = [data.ms + ' мс', q.code || 'Все кодексы']
  if (u.reviewed)
    stats.push(
      'Резюме в обзоре · ' + u.reviewed,
      'Вход ' +
        (u.prompt_tokens ?? '≈ ' + u.estimate) +
        ' · ответ ' +
        (u.completion_tokens ?? 'нет данных') +
        ' ток.',
    )
  else stats.push('Без завершённого обзора LLM')
  add(root, 'small', stats.join(' · '))
  const timing = fold(root, 'Время по этапам')
  for (const [name, ms] of Object.entries(data.timing || {}))
    add(timing, 'div', name + ' · ' + ms + ' мс')
  if (u.warning) add(root, 'p', u.warning)
  for (const cut of u.cuts || []) add(root, 'small', cut)
  if (q.required.length) {
    add(root, 'p', 'Обязательные · ' + q.required.join(', '))
    if (q.optional.length) add(root, 'p', 'Дополнительные · ' + q.optional.join(', '))
    if (q.excluded.length) add(root, 'p', 'Нерелевантные · ' + q.excluded.join(', '))
    if (q.note) add(root, 'p', q.note)
    metrics(root, data.metrics)
  }
  const keys = Object.keys(data.ranks)
  const positions = keys.map((key) => new Map(data.ranks[key].map((id, i) => [id, i + 1])))
  const ids = new Set([...data.ranks.combined, ...Object.values(data.ranks).flat(), ...q.required])
  add(root, 'h3', 'Позиции статей · ' + ids.size)
  const body = table(root, ['Статья', ...keys.map((k) => labels[k])])
  for (const id of ids) {
    const [cell] = row(body, ['', ...positions.map((m) => m.get(id) ?? '—')])
    const mark = q.required.includes(id)
      ? 'Обязательная'
      : q.optional.includes(id)
        ? 'Дополнительная'
        : q.excluded.includes(id)
          ? 'Нерелевантная'
          : ''
    if (mark) add(cell, 'strong', mark)
    action(cell, data.titles[id] || id, () => openArticle(id))
    add(cell, 'small', id)
    reasons(cell, data, id)
  }
}

export function showRun(id, fields) {
  return run(async () => {
    const report = await post('jobs/result', { id })
    add(out, 'h2', 'Эксперимент № ' + id + ' · первые ' + report.settings.k + ' статей')
    add(out, 'small', 'Эмбеддинги · ' + report.space + ' · LLM · ' + report.model)
    const params = fold(out, 'Параметры запуска')
    for (const [key, value] of Object.entries(report.settings))
      add(params, 'div', (fields[key]?.[0] || key) + ' · ' + value)
    const good = report.results.filter((r) => !r.error)
    add(
      out,
      'p',
      'Выполнено ' +
        good.length +
        ' из ' +
        report.results.length +
        ' · ' +
        good.reduce((n, r) => n + r.ms, 0) +
        ' мс',
    )
    const calls = good.map((r) => r.usage).filter((u) => u.reviewed)
    const measured = calls.filter((u) => u.prompt_tokens != null && u.completion_tokens != null)
    if (calls.length)
      add(
        out,
        'p',
        'Токены LLM по данным сервера · ' +
          (measured.length
            ? measured.reduce((n, u) => n + u.prompt_tokens + u.completion_tokens, 0)
            : 'нет данных') +
          ' · учтено вызовов ' +
          measured.length +
          ' из ' +
          calls.length,
      )
    if (report.results.length > 1 && good.length) metrics(out, report.averages)
    add(
      out,
      'small',
      'Полнота — доля обязательных статей в первых K. Точность — доля обязательных и дополнительных среди выданных до K. Неразмеченные позиции снижают точность. Прочерк означает отсутствие данных.',
    )
    for (const r of report.results) {
      const box = fold(out, (r.error ? 'Ошибка · ' : '') + r.question.query)
      if (report.results.length === 1) {
        box.open = true
        result(box, r)
      } else
        box.ontoggle = () => {
          if (box.open && !box.dataset.loaded) {
            box.dataset.loaded = '1'
            result(box, r)
          }
        }
    }
  })
}

export function runs(root, state, refresh) {
  const button = action(root, 'Обновить', refresh)
  button.id = 'labRefresh'
  const list = add(root, 'div')
  list.id = 'labRuns'
  if (!state.runs.length) add(list, 'p', 'Запусков пока нет. Начните со сравнения поиска.')
  pages(list, state.runs, (job) => {
    const line = add(list, 'div')
    const b = action(
      line,
      '№ ' +
        job.id +
        ' · ' +
        new Date(job.created).toLocaleString('ru') +
        ' · ' +
        states[job.status] +
        ' · ' +
        job.title,
      () => showRun(job.id, state.fields),
    )
    b.disabled = job.status !== 'done'
    if (job.error) add(line, 'small', job.error)
  })
}
