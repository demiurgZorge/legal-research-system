import { $, out, add } from '../core/dom.js'
import { page } from '../core/page.js'
import { rpc, post } from '../core/api.js'
import { run } from '../core/actions.js'
import { samples } from './export.js'

let checked = null,
  importing = false
function updateSave() {
  $('save').disabled = importing || !(checked && page.info?.writable && page.info.connected)
}
async function preview() {
  checked = null
  updateSave()
  const version = page.version
  const file = $('file').files[0]
  if (!file) throw Error('Выберите CSV')
  const data = { kind: $('kind').value, csv: await file.text() }
  const current = () =>
    version === page.version && file === $('file').files[0] && data.kind === $('kind').value
  if (!current()) return
  const result = await post('preview', data)
  if (!current()) return
  add(out, 'p', 'Строк ' + result.rows + ' · записей индекса ' + result.unique)
  await samples(out, result.sample)
  if (current() && result.unique) checked = data
}
async function importChecked() {
  if (!checked || importing) return
  importing = true
  const payload = checked
  updateSave()
  try {
    const result = await rpc('import', payload)
    if (checked === payload) checked = null
    $('policy').textContent = 'Обработано · ' + result.processed
  } catch (e) {
    $('policy').textContent = e.message
  } finally {
    importing = false
    updateSave()
  }
}
export function bindImport() {
  $('file').onchange = $('kind').onchange = () => {
    checked = null
    updateSave()
  }
  $('preview').onclick = () => run(preview, true, $('preview')).finally(updateSave)
  $('save').onclick = () => {
    if (
      confirm(
        'Записать проверенный CSV в базу? Связи понятий объединятся, резюме совпавших пунктов обновятся.',
      )
    )
      importChecked()
  }
  updateSave()
}
