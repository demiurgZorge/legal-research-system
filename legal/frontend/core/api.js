import { page } from './page.js'

export async function rpc(path, data = {}) {
  const res = await fetch('/' + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!res.ok && !res.headers.get('content-type')?.includes('json'))
    throw Error('HTTP ' + res.status)
  const value = await res.json()
  if (!res.ok || value.status === 'ERROR')
    throw Error(value.error || value.error_type || 'Ошибка запроса')
  return value
}
export class Superseded extends Error {}
export async function post(path, data = {}) {
  const stamp = page.version
  const value = await rpc(path, data)
  if (stamp !== page.version) throw new Superseded()
  return value
}
export function tool(name, args) {
  return post('tool', { tool: name, args })
}
