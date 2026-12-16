import { go } from '../workspace/navigation.js'
import { $, out, add } from '../core/dom.js'
import { page } from '../core/page.js'
import { post } from '../core/api.js'
import { run } from '../core/actions.js'
import { openReport, appendAnswer } from '../chat/history.js'
import { generate } from '../indexing/export.js'
import { showCase } from '../documents/contents.js'
import { refreshLinks } from '../workspace/links.js'
import { switchCase } from '../workspace/cases.js'

export async function openTask(job) {
  if (job.kind === 'practice/analyze')
    return go('practice', job.status === 'done' ? job.id : undefined)
  if (job.kind === 'lab')
    return switchCase(job.dialog, 'lab', job.status === 'done' ? job.id : 'runs')
  switchCase(
    job.dialog,
    job.kind.startsWith('case/') ? 'documents' : job.kind === 'ask' ? 'chat' : 'csv',
    ['study', 'extract'].includes(job.kind) ? 'legacy' : undefined,
  )
  if (job.status !== 'done') return
  if (job.kind === 'extract') run(() => generate(job.id))
  if (job.kind === 'ask') {
    const stamp = page.version
    try {
      const result = await post('jobs/result', { id: job.id })
      if (page.version === stamp) openReport(result.id)
    } catch (e) {
      if (page.version === stamp) $('status').textContent = e.message
    }
  }
  if (job.kind === 'study') add(out, 'p', 'Фрагмент сохранён в локальном архиве.')
}
export function onDone(job) {
  if (job.kind === 'lab') {
    if (page.tab === 'lab' && $('labRuns')?.isConnected && !out.childElementCount)
      $('labRefresh').click()
    return
  }
  refreshLinks()
  if (job.kind === 'ask' && page.tab === 'chat') appendAnswer(job)
  if (
    job.kind.startsWith('case/') &&
    page.tab === 'documents' &&
    $('output').querySelector('[data-study]')
  )
    showCase()
  if (job.kind === 'extract' && page.tab === 'csv' && !$('csvLegacy').hidden)
    run(() => generate(job.id))
}
export function inspectJob(job) {
  switchCase(job.dialog, 'context', job.id)
}
