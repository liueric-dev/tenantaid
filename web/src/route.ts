// Which screen is open, kept in the URL's hash so the browser's back button and a reload work: "#/issues" is the
// list, "#/issue/<id>" one issue, "#/issue/<id>/evidence" its photos, and no hash the first visit. An issue id
// means something only in this browser.
export type View = { name: 'first' | 'home' } | { name: 'issue' | 'evidence'; id: string }

export function parseHash(hash: string): View {
  if (hash === '#/issues') return { name: 'home' }
  const m = hash.match(/^#\/issue\/([\w-]+)(\/evidence)?$/)
  return m ? { name: m[2] ? 'evidence' : 'issue', id: m[1] } : { name: 'first' }
}

export function hashOf(view: View): string {
  if (view.name === 'home') return '#/issues'
  if (view.name === 'issue') return `#/issue/${view.id}`
  if (view.name === 'evidence') return `#/issue/${view.id}/evidence`
  return ''
}

export const sameView = (a: View, b: View) => hashOf(a) === hashOf(b)
