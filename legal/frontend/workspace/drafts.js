export class CaseDrafts {
  questions = new Map()
  codes = new Map()
  save(dialog, question, code) {
    this.questions.set(dialog, question)
    this.codes.set(dialog, code)
  }
  clearSent(dialog, question) {
    if (this.questions.get(dialog) === question) this.questions.delete(dialog)
  }
}
export const caseDrafts = new CaseDrafts()
