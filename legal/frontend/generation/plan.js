import { add, action, out } from '../core/dom.js'
import { run } from '../core/actions.js'
import { post } from '../core/api.js'
import { adjustFields, grid, limits, scope, options, select, versions, number } from './fields.js'

export function plan(root, info, show) {
  const form = add(root, 'form')
  const group = grid(form)
  select(group, 'Результат', 'kind', {
    concepts: 'Понятия',
    summaries: 'Резюме',
    both: 'Понятия и резюме',
  })
  select(group, 'Режим', 'mode', {
    missing: 'Только необработанные',
    all: 'Пересоздать все в области',
    changed: 'Новый или изменённый текст',
    version: 'Другая версия промпта',
    embed: 'Только эмбеддинги',
  })
  scope(form)
  const prompts = grid(form)
  for (const key of Object.keys(info.methods)) versions(prompts, info, key)
  const more = add(form, 'details')
  add(more, 'summary', 'Ограничения и повторы')
  limits(more)
  number(more, 'Повторов при ошибке модели', 'retries', 1, 0, 3)
  add(form, 'button', 'Рассчитать план')
  function update() {
    const embed = form.elements.mode.value === 'embed'
    adjustFields(form, form.elements.kind.value, embed)
    more.hidden = prompts.hidden = embed
    out.replaceChildren()
  }
  form.oninput = update
  update()
  form.onsubmit = (e) => {
    e.preventDefault()
    const snapshot = () => JSON.stringify(options(form))
    const value = snapshot()
    const data = JSON.parse(value)
    data.versions = {}
    for (const k of Object.keys(info.methods)) {
      data.versions[k] = Number(data[k])
      delete data[k]
    }
    run(
      async () => {
        const p = await post('generation/plan', { options: data })
        if (value !== snapshot()) return
        const card = add(out, 'article')
        add(card, 'h2', 'К обработке · ' + p.total)
        add(
          card,
          'p',
          'Корневых узлов ' +
            p.roots +
            ' · пропущено по режиму ' +
            p.skipped +
            ' · без текста или неподходящий уровень ' +
            p.empty,
        )
        add(
          card,
          'p',
          'Вызовов LLM без повторов ' +
            p.calls +
            ' · символов ' +
            p.chars.toLocaleString('ru') +
            ' · существующих результатов ' +
            p.existing,
        )
        add(
          card,
          'p',
          p.seconds == null
            ? 'Для оценки времени пока мало данных.'
            : 'Ориентировочно ' + Math.ceil(p.seconds / 60) + ' мин.',
        )
        if (!p.total || !info.writable) return
        add(
          card,
          'small',
          'Каждая операция сохраняется сразу. Пересоздание заменяет результат выбранного узла. Общие векторы понятий используются во всех связанных статьях.',
        )
        const start = action(card, 'Запустить обработку', () => {
          if (value !== snapshot()) return
          if (
            p.existing &&
            !confirm('Обновить существующие результаты в выбранной области · ' + p.existing + '?')
          )
            return
          run(
            async () => {
              await post('generation/start', { options: data, token: p.token })
              show('jobs')
            },
            false,
            start,
          )
        })
      },
      true,
      e.submitter,
    )
  }
}
