import { live } from './status.js'

export class JobQueue {
  jobs = []
  sending = new Set()
  submitted = new Set()
  version = 0
  snapshot = ''
  key(dialog, kind, doc) {
    return JSON.stringify([dialog, kind, String(doc ?? '')])
  }
  busy(dialog, kind, doc) {
    return (
      this.sending.has(this.key(dialog, kind, doc)) ||
      this.jobs.some(
        (job) =>
          job.dialog === dialog &&
          job.kind === kind &&
          live(job) &&
          (doc == null || String(job.document_id) === String(doc)),
      )
    )
  }
  completed(next) {
    return next.filter(
      (job) =>
        !live(job) &&
        (this.submitted.has(job.id) || this.jobs.some((old) => old.id === job.id && live(old))),
    )
  }
}
export const queue = new JobQueue()
