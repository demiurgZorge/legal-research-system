export const states = {
  running: 'В работе',
  queued: 'В очереди',
  stopping: 'Остановка после текущего вызова',
  saving: 'Сохранение',
  failed: 'Ошибка',
  done: 'Готово',
  cancelled: 'Отменено',
}
export const live = (j) => ['running', 'queued', 'stopping', 'saving'].includes(j.status)
