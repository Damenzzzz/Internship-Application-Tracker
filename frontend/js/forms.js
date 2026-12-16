import {byId, notice} from './render.js'
export function clear(form) {
  form.querySelector('.notice').replaceChildren()
  for (const input of form.querySelectorAll('[aria-describedby]')) {
    input.setAttribute('aria-invalid','false')
    byId(input.name + '-error').replaceChildren()
  }
}
function errors(form, fields) {
  let first
  for (const [name,message] of Object.entries(fields)) {
    const field = form.elements.namedItem(name)
    if (!field) continue
    first ||= field
    field.setAttribute('aria-invalid','true')
    byId(name + '-error').textContent = message
  }
  first?.focus()
}
export function submit(form, label, run) {
  form.onsubmit = async event => {
    event.preventDefault()
    const button = form.querySelector('[type=submit]')
    if (button.disabled) return
    clear(form)
    const data = Object.fromEntries(new FormData(form))
    const issues = {}
    for (const name of Object.keys(data)) {
      const field = form.elements.namedItem(name)
      if (name !== 'password' && name !== 'notes') data[name] = data[name].trim()
      if (field.required && !data[name]) issues[name] = 'This field is required.'
      else if (name === 'password' && data[name].length < 8) issues[name] = 'Use at least 8 characters.'
      else if (name === 'email' && (field.validity.typeMismatch || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(data[name]))) issues[name] = 'Enter a valid email.'
      else if (name === 'deadline' && !/^\d{4}-\d\d-\d\d$/.test(data[name])) issues[name] = 'Enter a valid date.'
      else if (field.maxLength > 0 && data[name].length > field.maxLength) issues[name] = 'Maximum length: ' + field.maxLength
    }
    if (Object.keys(issues).length) return errors(form, issues)
    const dialog = form.closest('dialog')
    const original = button.textContent
    form.setAttribute('aria-busy','true')
    button.disabled = true
    button.textContent = label
    if (dialog) dialog.oncancel = e=>e.preventDefault()
    for (const control of form.querySelectorAll('[type=button]')) control.disabled = true
    try {
      await run(data)
    } catch (error) {
      if (error.name === 'AbortError' || (dialog && !dialog.open)) return
      errors(form,error.fieldErrors || {})
      notice(form.querySelector('.notice'),error,()=>form.requestSubmit())
    } finally {
      form.setAttribute('aria-busy','false')
      if (dialog) dialog.oncancel = null
      button.textContent = original
      for (const control of form.querySelectorAll('button')) control.disabled = false
    }
  }
}
