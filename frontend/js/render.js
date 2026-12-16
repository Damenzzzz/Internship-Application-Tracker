import {statuses, descriptions, days, relative, date, time, steps} from './status.js'

export const byId = id => document.getElementById(id)
export function el(tag, text = '', style = '') {
  const node = document.createElement(tag)
  node.className = style
  node.textContent = text
  return node
}
export function action(label, handler, style = '') {
  const node = el('button', label, style)
  node.type = 'button'
  node.onclick = handler
  return node
}
export function group(style, ...children) {
  const node = el('div', '', style)
  node.append(...children)
  return node
}
export function notice(node, error, retry) {
  node.replaceChildren(error.message)
  if ((!error.status || error.status >= 500) && retry) node.append(action('Try again', retry))
}
let timer
export function toast(text) {
  clearTimeout(timer)
  const box = byId('mobile').open ? byId('mobile') : document.body
  box.append(byId('toast'))
  byId('toast').textContent = text
  timer = setTimeout(() => byId('toast').replaceChildren(), 4000)
}
export function summary(items) {
  const counts = statuses.map(s => [s, items.filter(x => x.status === s).length])
  counts.push(['Due in the next 14 days', items.filter(x =>
    ['Planned','Applied'].includes(x.status) && days(x.deadline) >= 0 && days(x.deadline) <= 14).length])
  counts.push(['Overdue', items.filter(x => x.status === 'Planned' && days(x.deadline) < 0).length])
  byId('summary').replaceChildren(...counts.map(([name, count]) =>
    group('metric', el('strong', count), el('span', name))))
}
function stamp(status) {
  const node = el('span', status, 'stamp ' + status)
  node.title = descriptions[status]
  return node
}
export function cards(items, filter, open, reset, add) {
  const list = byId('list')
  list.replaceChildren()
  if (!items.length) {
    const image = el('img')
    image.src = '/static/img/empty-folder.svg'
    image.alt = ''
    list.append(filter
      ? group('empty', el('h3', 'No applications with status ' + filter + '.'), action('Show all', reset))
      : group('empty', image, el('h3', 'No applications yet'), action('Add your first application', add, 'primary')))
    return
  }
  items.sort((a,b) => a.deadline.localeCompare(b.deadline) || a.company.localeCompare(b.company))
  for (const item of items) {
    const card = action('', () => open(item.id), 'file')
    card.dataset.id = item.id
    const tab = el('span', Array.from(item.company)[0], 'tab')
    tab.setAttribute('aria-hidden','true')
    card.append(tab, stamp(item.status), el('strong', item.company), el('span', item.position),
      el('time', date(item.deadline)), el('small', relative(item), days(item.deadline) < 0 ? 'late' : ''))
    list.append(card)
  }
}
export function detail(item, history, handlers) {
  const panel = el('article')
  const alert = el('div','','notice')
  alert.role = 'alert'
  alert.id = 'detail-error'
  panel.append(group('row', stamp(item.status), action('Close',handlers.close)),
    el('h2',item.company),el('p',item.position),alert,
    group('actions',action('Edit',()=>handlers.edit(item)),action('Delete',()=>handlers.remove(item),'danger')),
    el('h3','Deadline'),el('time',date(item.deadline)),el('h3','Notes'),
    el('p',item.notes || 'No notes yet.','notes'),el('h3','Next step'))
  const next = steps[item.status]
  if (next) {
    const buttons = group('actions')
    for (const [status,label] of Object.entries(next)) {
      buttons.append(action(label, e=>handlers.transition(status,e.target), buttons.childElementCount ? '' : 'primary'))
    }
    panel.append(buttons)
  } else panel.append(el('p','Final status. No further changes.'))
  const advice = el('div')
  advice.role = 'status'
  panel.append(group('advice',el('h3','Next Move'),advice,
    action('Suggest my next move',e=>handlers.suggest(advice,e.target))))
  const timeline = el('ol','','timeline')
  for (const event of history) {
    const entry = el('li',event.from_status ? event.from_status + ' → ' + event.to_status : 'Created as ' + event.to_status)
    entry.append(el('time',time(event.changed_at)))
    timeline.append(entry)
  }
  panel.append(el('h3','Status history'),timeline,el('time','Created ' + time(item.created_at)),
    el('time','Updated ' + time(item.updated_at)))
  return panel
}
