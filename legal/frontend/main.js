import { $ } from './core/dom.js'
import { page } from './core/page.js'
import { rpc } from './core/api.js'
import { bindNavigation } from './workspace/navigation.js'
import { bindTheme } from './workspace/theme.js'
import { historyView } from './chat/history.js'
import { bindGraph } from './graph/graph.js'
import { bindSearch } from './articles/search.js'
import { bindExport } from './indexing/export.js'
import { bindImport } from './indexing/import.js'
import { loadSettings, bindPreferences } from './settings/preferences.js'
import { openContext, bindContext } from './context/monitor.js'
import { watch } from './jobs/poll.js'
import { openTask, onDone, inspectJob } from './jobs/results.js'
import { showCase, bindDocuments } from './documents/contents.js'
import { bindUpload } from './documents/upload.js'
import { switchCase, updateCases, bindCases } from './workspace/cases.js'
import { openGeneration } from './generation/main.js'
import { openPractice } from './practice/main.js'
import { openLab } from './lab/main.js'
import { bindChat } from './chat/form.js'

function bindWorkspace() {
  bindNavigation({
    practice: openPractice,
    lab: openLab,
    csv: openGeneration,
    chat: historyView,
    documents: showCase,
    settings: loadSettings,
    context: openContext,
  })
  bindCases()
  bindChat()
  bindSearch()
  bindGraph()
  bindDocuments()
  bindUpload()
  bindExport()
  bindImport()
  bindPreferences()
  bindContext()
  $('close').onclick = () => $('reader').close()
}
async function startWorkspace() {
  try {
    page.info = await rpc('info')
    for (const [id, name] of Object.entries(page.info.sources)) $('code').add(new Option(name, id))
    $('mode').textContent = page.info.connected
      ? 'Корпус включён · 10 кодексов'
      : 'Локальный архив · корпус выключен'
    $('policy').textContent = page.info.writable
      ? 'Запись доступна после проверки файла.'
      : 'Запись выключена · corpus.allow_import = false'
    let active = 'default'
    try {
      active = localStorage.getItem('legal.case') || active
    } catch {}
    bindWorkspace()
    switchCase(active)
    watch({ updateCases, openTask, onDone, inspect: inspectJob })
  } catch (e) {
    $('status').textContent = e.message
  }
}
bindTheme()
startWorkspace()
