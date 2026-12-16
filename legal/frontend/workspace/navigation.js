import { $, out } from '../core/dom.js'
import { page } from '../core/page.js'

let onOpen
export function bindNavigation(handlers) {
  onOpen = handlers
  for (const b of document.querySelectorAll('nav button')) b.onclick = () => selectTab(b)
}
export function go(name, parameter) {
  selectTab(document.querySelector('[data-tab="' + name + '"]'), parameter)
}
function selectTab(b, parameter) {
  page.change(b.dataset.tab)
  document.querySelectorAll('nav button').forEach((n) => n.classList.toggle('active', n === b))
  $('heading').textContent = b.textContent
  for (const id of ['practice', 'chat', 'graph', 'csv', 'documents', 'settings', 'lab', 'context'])
    $(id).hidden = page.tab !== id
  $('search').hidden = !['find', 'concepts', 'summaries'].includes(page.tab)
  $('stats').hidden = page.tab === 'find'
  $('query').placeholder =
    page.tab === 'find' ? 'Номер статьи или слова из названия' : 'Фраза для семантического поиска'
  $('code').hidden = ['practice', 'csv', 'documents', 'settings', 'lab', 'context'].includes(page.tab)
  $('casebar').hidden = !['chat', 'documents', 'context'].includes(page.tab)
  $('history').hidden = page.tab !== 'chat'
  out.replaceChildren()
  $('status').textContent = ''
  onOpen[page.tab]?.(parameter)
}
