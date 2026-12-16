// Run with node tests/views.js. Import the same ES modules as the browser.
const assert = require('node:assert/strict')

class Element {
  constructor(tag) {
    this.tag = tag
    this.children = []
    this.textContent = ''
  }
  setAttribute(name, value) {
    this[name] = value
  }
  append(n) {
    this.children.push(n)
  }
  insertBefore(n, other) {
    this.children.splice(this.children.indexOf(other), 0, n)
  }
  text() {
    return [this.textContent, ...this.children.map((x) => x.text())].join(' ')
  }
}
const output = new Element('div')
global.document = {
  getElementById: (id) =>
    id === 'output' ? output : { value: 'Договоры', querySelector: () => ({}) },
  createElement: (t) => new Element(t),
  querySelectorAll: () => [],
}
async function test() {
  const { renderGraph } = await import('../legal/frontend/graph/graph.js')
  const { showReport } = await import('../legal/frontend/chat/report.js')
  const { page } = await import('../legal/frontend/core/page.js')
  const { titles } = await import('../legal/frontend/articles/titles.js')
  page.info = { connected: false, sources: { gk: 'ГК' } }
  titles.set('gk:art-1', 'Статья 1. Пример')
  await renderGraph({
    status: 'ok',
    toc: [
      {
        level: 'sec',
        id: 'gk:sec-I',
        name: 'Раздел I',
        children: [{ level: 'ch', id: 'gk:ch-1', name: 'Глава 1', children: [] }],
      },
    ],
  })
  assert.match(output.text(), /Раздел I.*Глава 1/)
  assert.doesNotMatch(output.text(), /gk:|level|children/)
  assert.equal(output.children[0].children[1].children[0].className, 'branch')
  output.children = []
  await renderGraph({ status: 'ok', table_number: 4, rows: [{ cells: ['Товар', 'Цена'] }] })
  assert.equal(output.children[1].children[0].tag, 'table')
  assert.match(output.text(), /Товар.*Цена/)
  assert.doesNotMatch(output.text(), /cells|row_number/)
  output.children = []
  showReport({
    claims: [],
    queries: [],
    selected: [],
    candidates: [],
    evidence: [],
    steps: 1,
    activity: [{ label: 'Инструменты', requested: true, ms: 3, lines: ['Чтение текста'] }],
  })
  assert.match(output.text(), /Ход исследования.*запросов модели к инструментам 1.*Чтение текста/s)
  const original = 'пункт [id: gk:art-1:p-1]\nТекст'
  for (const render of [
    () => renderGraph({ status: 'ok', node_id: 'gk:art-1', text: original }),
    () =>
      showReport({
        claims: [],
        candidates: [],
        selected: [],
        queries: [],
        evidence: [{ article: 'gk:art-1', point: 'gk:art-1', original }],
      }),
  ]) {
    output.children = []
    await render()
    assert.match(output.text(), /Статья 1. Пример.*gk:art-1.*Пункт 1.*Текст/s)
    assert.doesNotMatch(output.text(), /\[id:|queries|selected/)
  }
  output.children = []
  const { samples } = await import('../legal/frontend/indexing/export.js')
  const article = 'nk:art-379'
  const point = article + ':p-2:a-3'
  const node = { id: point, name: 'abz', level: 'a', path: ['пункт', 'abz'] }
  titles.set(article, 'Статья 379. Объект налогообложения')
  const evidence = [{ article, point, original: 'Текст' }]
  for (const render of [
    () => renderGraph({ status: 'ok', children: [node] }),
    () => renderGraph({ status: 'ok', node }),
    () => renderGraph({ status: 'ok', references: [{ target_id: point }] }),
    () => renderGraph({ status: 'ok', node_id: point, text: 'Текст' }),
    () => showReport({ status: 'specialist', special_result: {}, evidence }),
    () => showReport({ claims: [], queries: [], selected: [], candidates: [], evidence }),
    () => samples(output, [{ article_id: article, point_id: point, source_text: 'Текст' }]),
    () => samples(output, [{ article_id: article, source_text: 'abz [id: ' + point + ']\nТекст' }]),
  ]) {
    output.children = []
    await render()
    assert.match(output.text(), /Пункт 2 · Абзац 3/)
    assert.doesNotMatch(output.text(), /abz|\[id:/)
  }
  output.children = []
  const { renderCase } = await import('../legal/frontend/documents/contents.js')
  renderCase({
    summary: 'Спор об оплате',
    files: [{ name: 'Иск.docx', total: 7, summary: 'Взыскание долга' }],
  })
  assert.match(output.text(), /Спор об оплате.*Иск.docx.*Взыскание долга.*Читать с фрагмента/s)
}
test().catch((err) => {
  console.error(err)
  process.exitCode = 1
})
