export class PageState {
  tab = 'chat'
  version = 0
  info = null
  change(tab) {
    this.tab = tab
    this.version++
  }
}
export const page = new PageState()
