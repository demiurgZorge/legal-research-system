import { $, out } from '../core/dom.js'
import { page } from '../core/page.js'
import { post } from '../core/api.js'
import { run } from '../core/actions.js'
import { go } from '../workspace/navigation.js'
import { reportTitles, showReport } from './report.js'

export function historyView() {
  run(async () => {
    const reports = await post('history', { dialog: $('dialog').value })
    await reportTitles(reports)
    for (const report of reports.reverse()) showReport(report)
  })
}
export function openReport(id) {
  go('chat')
  run(async () => {
    const report = await post('report', { dialog: $('dialog').value, id })
    await reportTitles([report])
    showReport(report)
  })
}
export async function appendAnswer(job) {
  const stamp = page.version
  try {
    const result = await post('jobs/result', { id: job.id })
    const answer = await post('report', { dialog: job.dialog, id: result.id })
    await reportTitles([answer])
    if (stamp === page.version && !out.querySelector('[data-report="' + result.id + '"]')) {
      showReport(answer)
      out.prepend(out.lastElementChild)
    }
  } catch (e) {
    if (stamp === page.version) $('status').textContent = e.message
  }
}
