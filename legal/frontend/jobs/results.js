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
  switchCase(
    job.dialog,
    job.kind.startsWith('case/') ? 'documents' : job.kind === 'ask' ? 'chat' : 'csv',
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
  refreshLinks()
  if (job.kind === 'ask' && page.tab === 'chat') appendAnswer(job)
  if (
    job.kind.startsWith('case/') &&
    page.tab === 'documents' &&
    $('output').querySelector('[data-study]')
  )
    showCase()
  if (job.kind === 'extract' && page.tab === 'csv') run(() => generate(job.id))
}
export function inspectJob(job) {
  switchCase(job.dialog, 'context', job.id)
}
