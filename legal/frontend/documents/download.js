import { $, add } from '../core/dom.js'
import { rpc } from '../core/api.js'

const draftTypes = {
  txt: 'text/plain;charset=utf-8',
  pdf: 'application/pdf',
  docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
}
export function downloadButton(root, item, dialog) {
  const btn = add(root, 'button', '↓ ' + item.filename)
  btn.type = 'button'
  btn.className = 'download-draft'
  btn.onclick = async () => {
    btn.disabled = true
    try {
      const file = await rpc('drafts/download', { id: item.id, dialog })
      const bytes = Uint8Array.from(atob(file.content), (letter) => letter.charCodeAt(0))
      const mime = draftTypes[file.filename.split('.').pop().toLowerCase()]
      const link = document.createElement('a')
      const url = URL.createObjectURL(new Blob([bytes], { type: mime }))
      link.href = url
      link.download = file.filename
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 60000)
    } catch (e) {
      $('status').textContent = e.message
    } finally {
      btn.disabled = false
    }
  }
}
export function draftLinks(card, files) {
  const box = add(card, 'div')
  add(box, 'strong', 'Черновики для проверки')
  for (const f of files) {
    downloadButton(box, f, $('dialog').value)
    if (f.total) add(box, 'p', 'Итого по расчёту · ' + f.total)
  }
  add(box, 'small', 'Сверьте реквизиты, основания и суммы с материалами дела до использования.')
}
