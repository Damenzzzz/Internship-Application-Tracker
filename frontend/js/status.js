export const descriptions = {
  Planned: 'Preparing to apply',
  Applied: 'Application sent, waiting for a reply',
  Interview: 'In the interview process',
  Offer: 'Offer received, decision pending',
  Accepted: 'Offer accepted',
  Declined: 'Offer declined',
  Rejected: 'Not selected'
}
export const statuses = Object.keys(descriptions)
export const steps = {
  Planned: {Applied: 'Mark as applied'},
  Applied: {Interview: 'Move to interview', Rejected: 'Mark as rejected'},
  Interview: {Offer: 'Record an offer', Rejected: 'Mark as rejected'},
  Offer: {Accepted: 'Accept offer', Declined: 'Decline offer'}
}

export function days(deadline) {
  const now = new Date()
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())
  return (Date.parse(deadline) - today) / 86400000
}

export function relative(item) {
  if (!steps[item.status]) return ''
  const n = days(item.deadline)
  if (!n) return 'Due today'
  return (n < 0 ? 'Overdue by ' : 'Due in ') + Math.abs(n) + (Math.abs(n) === 1 ? ' day' : ' days')
}

export const date = value => new Date(value + 'T12:00:00').toLocaleDateString('en-GB', {dateStyle:'medium'})
export const time = value => new Date(value).toLocaleString('en-GB', {dateStyle:'medium', timeStyle:'short'})
