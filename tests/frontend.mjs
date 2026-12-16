import { cleanText, partLabel } from '../legal/frontend/articles/parts.js'
import test from 'node:test'
import assert from 'node:assert/strict'
import { CaseDrafts } from '../legal/frontend/workspace/drafts.js'
import { JobQueue } from '../legal/frontend/jobs/state.js'
import { page } from '../legal/frontend/core/page.js'
import { post, Superseded, tool } from '../legal/frontend/core/api.js'

test('Старый ответ не попадает в другое дело даже на той же вкладке', async (t) => {
  let release
  t.mock.method(
    globalThis,
    'fetch',
    () =>
      new Promise((resolve) => {
        release = resolve
      }),
  )
  const waiting = post('history', { dialog: 'A' })
  page.change('chat')
  release(Response.json([{ question: 'Из дела A' }]))
  await assert.rejects(waiting, Superseded)
})
test('Запрос инструмента и сообщение об ошибке сервера', async (t) => {
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    assert.equal(url, '/tool')
    assert.equal(options.method, 'POST')
    assert.deepEqual(JSON.parse(options.body), { tool: 'get_text', args: { node_id: 'gk:art-43' } })
    return Response.json({ error: 'Ошибка чтения' }, { status: 400 })
  })
  await assert.rejects(tool('get_text', { node_id: 'gk:art-43' }), /Ошибка чтения/)
})
test('Отправка не удаляет более свежий текст', () => {
  const drafts = new CaseDrafts()
  drafts.save('A', 'Второй вопрос', 'gk')
  drafts.clearSent('A', 'Первый вопрос')
  assert.equal(drafts.questions.get('A'), 'Второй вопрос')
})
test('Блокировка ограничена делом, типом действия и документом', () => {
  const queue = new JobQueue()
  const job = { dialog: 'A', kind: 'case/study', document_id: 3, status: 'running', id: 1 }
  queue.jobs = [job]
  assert.ok(queue.busy('A', 'case/study', '3'))
  assert.ok(!queue.busy('B', 'case/study', 3))
  assert.ok(!queue.busy('A', 'case/study', 4))
  assert.ok(!queue.busy('A', 'ask'))
  const done = { ...job, status: 'done' }
  assert.deepEqual(queue.completed([done]), [done])
  queue.jobs = [done]
  assert.ok(!queue.busy('A', 'case/study', 3))
  assert.deepEqual(queue.completed([done]), [])
})

test('Нумерация из ID графа сохраняет вложенность и пропуски', () => {
  assert.equal(partLabel('nk:art-379:p-2:a-3'), 'Пункт 2 · Абзац 3')
  assert.equal(partLabel('ak:art-12.10:p-4:p-4.1:a-2'), 'Пункт 4 · Подпункт 4.1 · Абзац 2')
  assert.equal(partLabel('gk:art-116^2:p-3^1'), 'Пункт 3^1')
  assert.equal(partLabel('ak:art-1:p-0'), '')
  assert.equal(partLabel('case:3:5'), '')
  const source = 'abz [id: nk:art-379:p-2:a-3]\nОдин\n\nabz [id: nk:art-379:p-2:a-8]\nДва'
  assert.equal(cleanText(source), 'Пункт 2 · Абзац 3\nОдин\n\nПункт 2 · Абзац 8\nДва')
})

test('Сохраняются текст, содержательные названия и уже указанные номера', () => {
  assert.equal(cleanText('Пункт 12. [id: gk:art-1:p-12]\r\nТекст'), 'Пункт 12\r\nТекст')
  assert.equal(cleanText('gk:art-1:p-5 [id: gk:art-1:p-5]'), 'Пункт 5')
  assert.equal(cleanText('Условия [id: gk:art-1:p-1]'), 'Пункт 1 · Условия')
  assert.equal(cleanText('абзац [id: nk:art-379:a-7]'), 'Абзац 7')
  assert.equal(
    cleanText('1. Текст без адреса\n2. Другой текст'),
    '1. Текст без адреса\n2. Другой текст',
  )
})
