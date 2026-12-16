import { add, action, out } from '../core/dom.js'
import { run } from '../core/actions.js'
import { post, rpc } from '../core/api.js'
import { fold } from '../lab/ui.js'

const labels = { queued: 'В очереди', paused: 'Пауза', stopped: 'Остановлено', done: 'Завершено' }
function duration(sec) {
  return (
    Math.floor(sec / 3600) +
    ' ч ' +
    Math.floor((sec % 3600) / 60) +
    ' мин ' +
    Math.round(sec % 60) +
    ' с'
  )
}
function log(id, offset = 0, errors = false) {
  run(async () => {
    const data = await post('generation/log', { id, offset, errors })
    add(out, 'h2', 'Журнал № ' + id)
    const config = fold(out, 'Промпты и параметры запуска')
    const { model, space, options, prompts } = data.config
    add(config, 'p', model + ' · ' + space)
    add(
      config,
      'p',
      'Область · ' +
        (options.root || options.code) +
        ' · глубина ' +
        (options.depth === -1 ? 'вся ветка' : options.depth),
    )
    if (options.kind !== 'concepts' && options.mode !== 'embed')
      add(config, 'p', `Резюме · от ${options.short} до ${options.long} слов · повторов при ошибке модели · ${options.retries}`)
    if (options.first || options.last)
      add(
        config,
        'p',
        'Статьи ' + (options.first || 'с начала') + ' — ' + (options.last || 'до конца'),
      )
    if (options.mode === 'embed') add(config, 'p', 'Только обновление эмбеддингов')
    else
      for (const prompt of Object.values(prompts)) {
        add(
          config,
          'h3',
          (prompt.kind === 'concepts' ? 'Понятия' : 'Резюме') + ' · версия ' + prompt.id,
        )
        add(config, 'pre', prompt.system + '\n\n' + prompt.template)
      }
    if (!data.items.length) add(out, 'p', 'Записей пока нет')
    for (const row of data.items) {
      const u = row.unit
      const card = fold(
        out,
        u.node +
          ' · ' +
          u.title +
          ' · ' +
          (row.error ? 'Ошибка' : row.result.values.length + ' записей'),
      )
      add(
        card,
        'small',
        row.seconds.toFixed(2) + ' с · ' + (u.kind === 'concepts' ? 'Понятия' : 'Резюме'),
      )
      add(card, 'pre', row.error || row.result.values.join('\n') || 'Нет понятий')
      add(card, 'pre', u.text)
    }
    if (offset) action(out, 'Назад', () => log(id, offset - 20, errors))
    if (data.more) action(out, 'Далее', () => log(id, offset + 20, errors))
    out.scrollIntoView({ block: 'nearest' })
  })
}

export function jobs(root, info, show, param, current) {
  const list = add(root, 'div')
  async function refresh() {
    if (!current()) return
    try {
      const rows = await rpc('generation/jobs')
      if (!current()) return
      list.replaceChildren()
      if (!rows.length) add(list, 'p', 'Здесь появятся процессы после запуска генерации.')
      for (const j of rows) {
        const card = add(list, 'article')
        const completed = j.done + j.errors
        const avg = completed ? j.elapsed / completed : 0
        const status = j.current && j.status === 'queued' ? 'В работе' : labels[j.status]
        add(
          card,
          'h3',
          '№ ' +
            j.id +
            ' · ' +
            j.code +
            ' · ' +
            (info.methods[j.kind]?.label || 'Оба метода') +
            ' · ' +
            status,
        )
        add(card, 'small', new Date(j.created).toLocaleString('ru'))
        const bar = add(card, 'progress')
        bar.max = j.total
        bar.value = completed
        add(
          card,
          'strong',
          completed + ' из ' + j.total + ' · ' + ((100 * completed) / j.total).toFixed(1) + ' %',
        )
        if (j.current)
          add(card, 'p', (j.status === 'queued' ? '' : 'Завершается текущий узел · ') + j.current)
        add(
          card,
          'p',
          'Результатов ' +
            (j.outputs || 0) +
            ' · повторно использовано векторов ' +
            (j.reused || 0) +
            ' · ошибок ' +
            j.errors,
        )
        if (completed)
          add(
            card,
            'small',
            'Обработка ' +
              duration(j.elapsed) +
              ' · ' +
              avg.toFixed(1) +
              ' с на операцию' +
              (j.status === 'queued'
                ? ' · осталось около ' + duration(avg * (j.total - completed))
                : ''),
          )
        const buttons = add(card, 'div')
        function control(label, op) {
          const btn = action(buttons, label, () => {
            if (op === 'stop' && !confirm('Остановить процесс? Готовые результаты сохранятся.'))
              return
            run(
              async () => {
                await post('generation/control', { id: j.id, action: op })
                show('jobs')
              },
              false,
              btn,
            )
          })
        }
        if (j.status === 'queued') control('Пауза', 'pause')
        if (j.status === 'paused' && info.writable) control('Продолжить', 'resume')
        if (['queued', 'paused'].includes(j.status)) control('Остановить', 'stop')
        if (j.status === 'done' && j.errors && info.writable) control('Повторить ошибки', 'retry')
        action(buttons, 'Последние результаты', () => log(j.id))
        if (j.errors) action(buttons, 'Ошибки', () => log(j.id, 0, true))
      }
      if (rows.some((r) => r.current || r.status === 'queued')) setTimeout(refresh, 1700)
    } catch (e) {
      if (current()) list.textContent = e.message
    }
  }
  return refresh()
}
