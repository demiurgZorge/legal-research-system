import { $ } from '../core/dom.js'
import { page } from '../core/page.js'
import { rpc } from '../core/api.js'
import { showCase } from './contents.js'
import { refreshLinks } from '../workspace/links.js'

export function fileContent(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result.split(',')[1])
    reader.onerror = () => reject(Error('Ошибка чтения'))
    reader.readAsDataURL(file)
  })
}
export function bindUpload() {
  $('upload').onsubmit = async (e) => {
    e.preventDefault()
    const control = e.submitter,
      dialog = $('dialog').value
    if (control.disabled) return
    const stamp = page.version
    const files = Array.from($('materials').files)
    control.disabled = true
    const notes = []
    try {
      for (const file of files) {
        try {
          if (file.size > 20 * 1024 ** 2) throw Error('Файл больше 20 МиБ')
          const result = await rpc('case/upload', {
            dialog,
            name: file.name,
            content: await fileContent(file),
          })
          notes.push(
            file.name + (result.duplicate ? ' · использована сохранённая версия' : ' · сохранён'),
          )
        } catch (error) {
          notes.push(file.name + ' · ' + error.message)
        }
      }
      if (dialog === $('dialog').value) {
        $('materials').value = ''
        refreshLinks()
        if (page.tab === 'documents' && page.version === stamp) {
          await showCase()
          if (dialog === $('dialog').value && page.tab === 'documents')
            $('status').textContent = notes.join(' · ')
        }
      }
    } finally {
      control.disabled = false
    }
  }
}
