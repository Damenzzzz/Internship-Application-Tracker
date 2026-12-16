import {request, token, changeSession} from './api.js'
import {descriptions, statuses} from './status.js'
import {byId, el, group, action, cards, summary, detail, notice, toast} from './render.js'
import {submit, clear} from './forms.js'

const list = byId('list')
const side = byId('side')
const mobile = byId('mobile')
const content = byId('mobile-content')
const wide = matchMedia('(min-width: 960px)')
const credentials = byId('credentials')
const record = byId('record')
const endpoint = '/applications'
let selected, filter = '', registering = false
let listVersion = 0, detailVersion = 0
const busy = (node,value) => node.setAttribute('aria-busy',String(value))
const cardFor = id => [...list.querySelectorAll('button[data-id]')].find(x=>x.dataset.id === String(id))
byId('today').textContent = new Date().toLocaleDateString('en-GB',{dateStyle:'long'})

function authMode(create) {
  registering = create
  clear(credentials)
  byId('password').value = ''
  byId('password').autocomplete = create ? 'new-password' : 'current-password'
  byId('welcome').textContent = create ? 'Create account' : 'Welcome back'
  byId('signin').setAttribute('aria-pressed',String(!create))
  byId('signup').setAttribute('aria-pressed',String(create))
  credentials.querySelector('[type=submit]').textContent = create ? 'Create account' : 'Sign in'
}
byId('signin').onclick = () => authMode(false)
byId('signup').onclick = () => authMode(true)
function resetSession(expired = false) {
  changeSession(null)
  editing = null
  listVersion++
  closeDetails(false)
  for (const dialog of document.querySelectorAll('dialog')) dialog.close()
  for (const form of document.forms) {
    form.reset()
    clear(form)
  }
  for (const id of ['list','list-error','summary','email','question','toast']) byId(id).replaceChildren()
  filter = ''
  byId('workspace').hidden = byId('identity').hidden = true
  byId('auth').hidden = false
  authMode(false)
  if (expired) credentials.querySelector('.notice').textContent = 'Your session has ended. Please sign in again.'
  byId('address').focus()
}
window.addEventListener('expired',()=>resetSession(true))
byId('logout').onclick = () => resetSession()
function enter(email) {
  byId('auth').hidden = true
  byId('identity').hidden = byId('workspace').hidden = false
  byId('email').textContent = email
  refresh()
}
function sessionEmail() {
  try {
    const payload = token().split('.')[1].replace(/-/g,'+').replace(/_/g,'/')
    const claims = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(payload),c=>c.charCodeAt(0))))
    return [claims.email,claims.sub].find(value=>typeof value === 'string' && value.includes('@')) || 'Signed in'
  } catch {
    return 'Signed in'
  }
}
submit(credentials,'Please wait…',async data=>{
  const created = registering
  if (created) {
    await request('POST','/auth/register',data)
    authMode(false)
  }
  const result = await request('POST','/auth/login',data)
  changeSession(result.access_token)
  credentials.reset()
  enter(data.email.toLowerCase())
  if (created) toast('Account created.')
})

function choose(status) {
  filter = status
  closeDetails(false)
  refresh()
}
for (const status of ['',...statuses]) {
  const button = action(status || 'All',()=>choose(status))
  button.title = descriptions[status] || 'All applications'
  button.dataset.status = status
  byId('filters').append(button)
}
async function refresh() {
  const version = ++listVersion
  for (const button of byId('filters').children) button.setAttribute('aria-pressed',String(filter === button.dataset.status))
  const alert = byId('list-error')
  alert.replaceChildren()
  list.textContent = 'Loading applications…'
  busy(list,true)
  busy(byId('summary'),true)
  try {
    const [all, subset] = await Promise.all([request('GET',endpoint),
      filter ? request('GET',endpoint + '?status=' + encodeURIComponent(filter)) : null])
    if (version !== listVersion) return
    summary(all)
    cards(subset || all, filter, openDetails, ()=>choose(''), ()=>edit())
    if (selected) cardFor(selected)?.setAttribute('aria-current','true')
  } catch (error) {
    if (version !== listVersion) return
    list.replaceChildren()
    byId('summary').replaceChildren()
    notice(alert,error,refresh)
  } finally {
    if (version === listVersion) {
      busy(list,false)
      busy(byId('summary'),false)
    }
  }
}
byId('refresh').onclick = () => choose(filter)
function closeDetails(focus = true) {
  document.body.append(byId('toast'))
  const trigger = cardFor(selected)
  selected = null
  detailVersion++
  trigger?.removeAttribute('aria-current')
  mobile.close()
  content.replaceChildren()
  side.replaceChildren(group('empty',el('h3','Application details'),el('p','Select a folder to view its notes and status history.')))
  if (focus) (trigger || byId('add')).focus()
}
mobile.oncancel = e=>{e.preventDefault();closeDetails()}
wide.onchange = () => {
  if (!selected) return
  document.body.append(byId('toast'))
  if (wide.matches) {
    mobile.close()
    side.replaceChildren(...content.childNodes)
  } else {
    content.replaceChildren(...side.childNodes)
    mobile.showModal()
  }
}
function panel() {
  return wide.matches ? side : content
}
async function openDetails(id, message = '') {
  document.body.append(byId('toast'))
  const version = ++detailVersion
  cardFor(selected)?.removeAttribute('aria-current')
  selected = id
  cardFor(id)?.setAttribute('aria-current','true')
  const loading = el('p','Loading details and history…')
  busy(loading,true)
  panel().replaceChildren(loading,action('Close',()=>closeDetails()))
  if (!wide.matches && !mobile.open) mobile.showModal()
  const path = endpoint + '/' + id
  try {
    const [item,history] = await Promise.all([request('GET',path),request('GET',path+'/history')])
    if (version !== detailVersion) return
    panel().replaceChildren(detail(item,history,{
      close:()=>closeDetails(),edit,remove,
      transition:(status,button)=>transition(id,status,button),
      suggest:(node,button)=>suggest(id,node,button)
    }))
    byId('detail-error').textContent = message
    if (mobile.open) mobile.scrollTop = 0
    else side.scrollTop = 0
    if (!byId('editor').open && !byId('confirm').open) panel().querySelector('button').focus({preventScroll:true})
  } catch (error) {
    if (version !== detailVersion) return
    const alert = el('div','','notice')
    alert.role = 'alert'
    panel().replaceChildren(alert,action('Close',()=>closeDetails()))
    notice(alert,error,()=>openDetails(id))
  }
}
async function suggest(id,node,button) {
  button.disabled = true
  busy(node,true)
  node.textContent = 'Preparing advice…'
  try {
    const result = await request('POST',endpoint+'/'+id+'/next-move')
    node.replaceChildren(el('span',result.source === 'claude' ? 'Claude' : 'Rule-based','badge'),el('p',result.advice))
  } catch (error) {
    const alert = el('div','','notice')
    alert.role = 'alert'
    node.replaceChildren(alert)
    notice(alert,error,()=>suggest(id,node,button))
  } finally {
    busy(node,false)
    button.disabled = false
  }
}
async function transition(id,status,button) {
  const version = detailVersion
  const controls = button.closest('article').querySelectorAll('.actions button')
  const label = button.textContent
  button.textContent = 'Saving…'
  busy(button.parentNode,true)
  controls.forEach(b=>b.disabled=true)
  try {
    await request('PATCH',endpoint+'/'+id+'/status',{status})
    refresh()
    if (version === detailVersion) openDetails(id)
    toast('Status updated.')
  } catch (error) {
    if (version !== detailVersion) return
    if (error.status === 409) {
      refresh()
      openDetails(id,error.message)
    } else notice(byId('detail-error'),error,()=>transition(id,status,button))
  } finally {
    controls.forEach(b=>b.disabled=false)
    busy(button.parentNode,false)
    button.textContent = label
  }
}
let editing = null
function edit(item) {
  editing = item?.id
  clear(record)
  record.reset()
  byId('form-title').textContent = item ? 'Edit application' : 'Add application'
  if (item) for (const name of ['company','position','deadline','notes']) record.elements[name].value = item[name]
  byId('editor').showModal()
}
byId('add').onclick = ()=>edit()
submit(record,'Saving…',async data=>{
  const item = editing ? await request('PATCH',endpoint+'/'+editing,data) : await request('POST',endpoint,data)
  byId('editor').close()
  if (!editing) filter = ''
  refresh()
  openDetails(item.id)
  toast(editing ? 'Changes saved.' : 'Application added.')
})
function remove(item) {
  clear(byId('removal'))
  byId('question').textContent = 'Delete the application to ' + item.company + '?'
  byId('confirm').showModal()
}
submit(byId('removal'),'Deleting…',async ()=>{
  await request('DELETE',endpoint+'/'+selected)
  byId('confirm').close()
  closeDetails(false)
  byId('add').focus()
  refresh()
  toast('Application deleted.')
})
for (const button of document.querySelectorAll('[data-close]')) button.onclick = ()=>button.closest('dialog').close()
closeDetails(false)
if (token()) enter(sessionEmail())
else resetSession()
