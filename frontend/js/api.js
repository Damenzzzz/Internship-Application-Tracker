const key = 'iat.token'
export const token = () => sessionStorage.getItem(key)
let controller = new AbortController()

export function changeSession(value) {
  controller.abort()
  controller = new AbortController()
  if (value) sessionStorage.setItem(key, value)
  else sessionStorage.removeItem(key)
}

export class ApiError extends Error {
  constructor(status, message, fieldErrors = {}) {
    super(message)
    this.status = status
    this.fieldErrors = fieldErrors
  }
}

export async function request(method, path, body) {
  const headers = {}
  const {signal} = controller
  if (token()) headers.Authorization = 'Bearer ' + token()
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  let response, data
  try {
    response = await fetch('/api' + path, {
      method, headers, signal, body: JSON.stringify(body), cache: 'no-store'
    })
    if (response.status !== 204) data = await response.text()
  } catch {
    signal.throwIfAborted()
    throw new ApiError(0, "Can't reach the server. Check your connection and try again.")
  }
  signal.throwIfAborted()
  if (response.status === 204) return null
  try {
    data = JSON.parse(data)
  } catch {
    if (response.ok) throw new ApiError(502, 'Invalid server response.')
    data = {}
  }
  if (response.ok) return data
  const status = response.status
  const detail = data?.detail
  const fields = Object.create(null)
  if (status === 422 && Array.isArray(detail)) {
    for (const item of detail) {
      const name = item.loc.at(-1)
      fields[name] = [fields[name], item.msg].filter(Boolean).join(' ')
    }
  }
  let message = typeof detail === 'string' ? detail : 'Please check your input.'
  if (status >= 500) message = 'The server could not complete your request.'
  if (status === 404) message = 'This application was not found.'
  if (status === 401) {
    if (!path.startsWith('/auth/')) {
      changeSession(null)
      window.dispatchEvent(new Event('expired'))
    }
    message = 'Email or password is incorrect.'
  }
  throw new ApiError(status, message, fields)
}
