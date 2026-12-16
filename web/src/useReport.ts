// The report flow (build steps 2 and 4): a description, a photo or a picked problem, the questions, the address,
// then the notice; and photos kept as evidence for an issue already known (Task 016).
// Every change to the record goes through the store's reducer; this hook only holds what is in flight.
import { useEffect, useRef, useState } from 'react'
import * as api from './api'
import { AGENT, EVIDENCE, PHOTO_STEPS, PROBLEM_TITLES } from './copy'
import { friendlyError } from './errors'
import { findingFor, forIssue, looksLikeQuestion, reportOf, settleSeveral, splitFindings } from './report'
import { useStore } from './state/context'
import { item, newIssue } from './state/reducer'
import type { Home, ThreadItem } from './state/types'

export type Work = { steps: string[]; slow: boolean; skip?: () => void }
export type Failure = { message: string; retry?: () => void; pick: boolean }

const SLOW_MS = 10_000 // build-spec component 8: the slow-records note
const without = <T,>(map: Record<string, T>, key: string) => {
  const { [key]: _, ...rest } = map
  return rest
}

export function useReport() {
  const [store, dispatch] = useStore()
  // Calls finish after renders; they read the record as it is then, not as it was when they started.
  const latest = useRef(store)
  useEffect(() => {
    latest.current = store
  })
  const [work, setWork] = useState<Record<string, Work>>({})
  const [explaining, setExplaining] = useState<Record<string, boolean>>({})
  const [quoteFailed, setQuoteFailed] = useState<Record<string, boolean>>({}) // /api/explain failed for this issue
  const [failed, setFailed] = useState<Record<string, Failure>>({})
  const noBuilding = useRef(new Set<string>()) // issues where the tenant chose to go on without building facts
  const runs = useRef<Record<string, number>>({}) // the newest call per issue; an older one's answer is dropped

  const issueOf = (id: string) => latest.current.issues.find((i) => i.id === id)
  const post = (issueId: string, role: ThreadItem['role'], kind: string, payload: Record<string, unknown> = {}) =>
    dispatch({ type: 'post', issueId, item: item(role, kind, payload) })
  const say = (issueId: string, text: string) => post(issueId, 'agent', 'text', { text })

  async function run<T>(
    issueId: string,
    steps: string[],
    call: (signal: AbortSignal) => Promise<T>,
    done: (result: T) => void,
    onSlow?: () => void,
    pickable = true, // a failure offers "Pick the problem yourself" where the API says the model is down
  ) {
    const token = (runs.current[issueId] ?? 0) + 1
    runs.current[issueId] = token
    const current = () => runs.current[issueId] === token
    const ctl = new AbortController()
    setFailed((f) => without(f, issueId))
    setWork((w) => ({ ...w, [issueId]: { steps, slow: false } }))
    const timer = onSlow
      ? setTimeout(() => {
          if (!current()) return
          const skip = () => {
            ctl.abort()
            onSlow()
          }
          setWork((w) => (w[issueId] ? { ...w, [issueId]: { ...w[issueId], slow: true, skip } } : w))
        }, SLOW_MS)
      : undefined
    try {
      const result = await call(ctl.signal)
      if (current()) done(result)
    } catch (e) {
      if ((e instanceof DOMException && e.name === 'AbortError') || !current()) return
      const f = friendlyError(e)
      const retry = f.retry ? () => void run(issueId, steps, call, done, onSlow, pickable) : undefined
      setFailed((x) => ({ ...x, [issueId]: { message: f.message, pick: pickable && f.pickYourself, retry } }))
    } finally {
      clearTimeout(timer)
      if (current()) setWork((w) => without(w, issueId))
    }
  }

  const addressFor = (issueId: string) => (noBuilding.current.has(issueId) ? undefined : latest.current.home?.address)
  const steps = (first: string, address?: string) => (address ? [first, 'Looking up your building'] : [first])
  const nothingFound = (issueId: string, text: string) => {
    dispatch({ type: 'update_issue', issueId, patch: { problem_type: null, title: 'New issue', analysis: null } })
    say(issueId, text)
  }

  // An analysis for this issue's problem: ask what's missing, then the address, then show the notice.
  function land(issueId: string, a: api.Analysis, answers: api.Answers, first: boolean) {
    const f = a.findings[0]
    dispatch({ type: 'update_issue', issueId, patch: { problem_type: f.problem_type, title: PROBLEM_TITLES[f.problem_type] ?? f.title } })
    dispatch({ type: 'set_analysis', issueId, analysis: a, answers })
    if (f.outcome === 'needs_answer') {
      say(issueId, first ? AGENT.intro(f.problem_type, Boolean(a.photo)) : AGENT.more)
      post(issueId, 'agent', 'questions', {
        groups: [{ type: f.problem_type, questions: f.questions, possible: f.possible_outcomes ?? [], known: a.facts_from_description ?? {} }],
        retake: a.photo ? (f.retake_request ?? null) : null,
      })
      return
    }
    if (!a.building && !latest.current.home && !noBuilding.current.has(issueId)) {
      say(issueId, AGENT.needAddress)
      post(issueId, 'agent', 'address')
      return
    }
    post(issueId, 'agent', 'notice', { rule_id: f.rule_id })
    explain(issueId, a)
  }

  // The checked quotes and the written explanation, after the notice is up.
  function explain(issueId: string, a: api.Analysis) {
    setExplaining((x) => ({ ...x, [issueId]: true }))
    setQuoteFailed((x) => without(x, issueId))
    api
      .explain(a)
      .then((r) => dispatch({ type: 'set_analysis', issueId, analysis: r }))
      // The notice stands without its quote (the class and deadline came from code), and says the quote wasn't checked.
      .catch(() => setQuoteFailed((x) => ({ ...x, [issueId]: true })))
      .finally(() => setExplaining((x) => without(x, issueId)))
  }

  // Nothing confirmed: nothing is kept (issues.ts, isListed), so the thread says so and offers the way back.
  const saidNo = (issueId: string) => {
    nothingFound(issueId, AGENT.saidNo)
    post(issueId, 'agent', 'chips', { chips: ['home'] })
  }

  // A card with several problems was answered: open an issue for each one the tenant confirmed.
  function settle(issueId: string, a: api.Analysis, answers: api.Answers) {
    const noHome = !latest.current.home && !noBuilding.current.has(issueId)
    const s = settleSeveral(a, noHome)
    if (s.kind === 'none') return saidNo(issueId)
    if (s.kind === 'one') return land(issueId, s.part.analysis, answers, false)
    if (s.kind === 'address') {
      dispatch({ type: 'set_analysis', issueId, analysis: a, answers })
      say(issueId, AGENT.needAddress)
      post(issueId, 'agent', 'address')
      return
    }
    const head = issueOf(issueId)
    const note = head?.note
    // Each issue keeps the same report: the description, or the photo and its evidence copy.
    const others = s.rest.map((p) => {
      const other = newIssue({ id: crypto.randomUUID(), note, answers, photo_ids: head?.photo_ids ?? [], evidence: head?.evidence ?? [] })
      dispatch({ type: 'add_issue', issue: other })
      if (noBuilding.current.has(issueId)) noBuilding.current.add(other.id)
      if (note) post(other.id, 'tenant', 'text', { text: note })
      for (const e of other.evidence) post(other.id, 'tenant', 'photo', { evidence_id: e.id })
      return { id: other.id, part: p }
    })
    say(issueId, AGENT.opened)
    post(issueId, 'agent', 'issue_links', { ids: others.map((o) => o.id) })
    land(issueId, s.head.analysis, answers, false)
    for (const o of others) land(o.id, o.part.analysis, answers, false)
  }

  // A first report's answer: the problems it found, each to be confirmed. `nothingChips`: what to offer when it
  // found none (a photo can't be asked as a question).
  function found(issueId: string, a: api.Analysis, nothingChips: string[]) {
    if (a.safety) return post(issueId, 'agent', 'safety', a.safety)
    const [head, ...rest] = splitFindings(a)
    if (!head) {
      nothingFound(issueId, a.photo ? AGENT.nothingInPhoto : AGENT.nothingFound)
      post(issueId, 'agent', 'chips', { chips: nothingChips })
      return
    }
    if (!rest.length) return land(issueId, head.analysis, {}, true)
    // Several problems: one card asks about each, and the issues open once the tenant confirms them.
    const parts = [head, ...rest]
    dispatch({ type: 'set_analysis', issueId, analysis: a })
    say(issueId, AGENT.several(parts.length, Boolean(a.photo)))
    post(issueId, 'agent', 'questions', {
      groups: parts.map((p) => ({
        type: p.type,
        questions: p.analysis.findings[0].questions,
        possible: p.analysis.findings[0].possible_outcomes ?? [],
        known: a.facts_from_description ?? {},
      })),
      retake: a.photo ? (head.analysis.findings[0].retake_request ?? null) : null,
    })
  }

  function describe(issueId: string, note: string) {
    const address = addressFor(issueId)
    run(
      issueId,
      steps('Reading what you wrote', address),
      (signal) => api.analyze({ note, address, explain: false, signal }),
      (a) => found(issueId, a, ['ask', 'pick']),
      address ? () => (noBuilding.current.add(issueId), describe(issueId, note)) : undefined,
    )
  }

  // The photo in the thread, and the line that says it was kept as evidence.
  function showPhoto(issueId: string, copy: api.EvidenceCopy) {
    dispatch({ type: 'add_evidence', issueId, copy })
    post(issueId, 'tenant', 'photo', { evidence_id: copy.id })
    post(issueId, 'agent', 'evidence_saved', { evidence_id: copy.id })
  }

  // A report with a photo (build step 4): one upload is read for problems and kept as evidence.
  function photo(issueId: string, file: File) {
    const address = addressFor(issueId)
    run(
      issueId,
      address ? [...PHOTO_STEPS, 'Looking up your building'] : PHOTO_STEPS,
      (signal) => api.analyze({ file, address, explain: false, signal }),
      (a) => {
        if (a.evidence) showPhoto(issueId, a.evidence)
        // Before the problem is set, so the issue is never taken for a picked one (issues.ts, isConfirmed).
        if (a.photo) dispatch({ type: 'update_issue', issueId, patch: { note: undefined, photo_ids: [a.photo.id] } })
        found(issueId, a, ['pick'])
      },
      address ? () => (noBuilding.current.add(issueId), photo(issueId, file)) : undefined,
    )
  }

  // A photo for an issue already known: kept as evidence, no model call (Task 016).
  function attach(issueId: string, file: File) {
    run(
      issueId,
      [EVIDENCE.saving],
      (signal) => api.addEvidence(file, latest.current.home?.address, signal),
      (copy) => showPhoto(issueId, copy),
      undefined,
      false,
    )
  }

  // The same report again with the answers: the note for a description, the photo's id for a photo, the type for a
  // picked problem.
  function followUp(issueId: string, answers: api.Answers) {
    const issue = issueOf(issueId)
    if (!issue) return
    const address = addressFor(issueId)
    run(
      issueId,
      steps('Checking what the law says', address),
      (signal) =>
        api.analyze({
          ...reportOf(issue),
          answers,
          address,
          explain: false,
          signal,
        }),
      (a) => {
        if (!issue.problem_type) return settle(issueId, a, answers) // the card asked about several problems
        const f = findingFor(a, issue.problem_type)
        if (!f) return saidNo(issueId) // the tenant said it isn't this problem
        land(issueId, forIssue(a, f), answers, false)
      },
      address ? () => (noBuilding.current.add(issueId), followUp(issueId, answers)) : undefined,
    )
  }

  function chat(issueId: string, text: string) {
    const issue = issueOf(issueId)
    run(
      issueId,
      ['Checking the law'],
      () => api.ask(text, issue?.analysis ?? null, issue ? turns(issue.thread) : []),
      (r) => post(issueId, 'agent', 'text', { text: r.answer, citations: r.citations }),
    )
  }

  function pick(issueId: string, type: string, index?: number) {
    if (index !== undefined) dispatch({ type: 'patch_item', issueId, index, payload: { picked: type } })
    // A picked problem is followed up by its type, not the description or the photo (which stays as evidence).
    dispatch({ type: 'update_issue', issueId, patch: { note: undefined, photo_ids: [], problem_type: type, title: PROBLEM_TITLES[type] } })
    const address = addressFor(issueId)
    run(
      issueId,
      steps('Checking what the law says', address),
      (signal) => api.analyze({ problemType: type, address, explain: false, signal }),
      (a) => {
        const f = findingFor(a, type)
        if (f) land(issueId, forIssue(a, f), {}, true)
      },
      address ? () => (noBuilding.current.add(issueId), pick(issueId, type)) : undefined,
    )
  }

  return {
    work,
    explaining,
    quoteFailed,
    failed,

    start(text: string): string {
      const issue = newIssue({ id: crypto.randomUUID(), note: text })
      dispatch({ type: 'add_issue', issue })
      post(issue.id, 'tenant', 'text', { text })
      if (looksLikeQuestion(text)) chat(issue.id, text)
      else describe(issue.id, text)
      return issue.id
    },

    // A report that starts with a photo: from the home or the first visit.
    startWithPhoto(file: File): string {
      const issue = newIssue({ id: crypto.randomUUID() })
      dispatch({ type: 'add_issue', issue })
      photo(issue.id, file)
      return issue.id
    },

    // A photo sent in an issue: read for problems while none is settled, otherwise kept as evidence.
    sendPhoto(issueId: string, file: File) {
      if (issueOf(issueId)?.problem_type) attach(issueId, file)
      else photo(issueId, file)
    },

    attach,

    // A message typed in an issue: a new description while no problem is settled, otherwise a question.
    send(issueId: string, text: string) {
      post(issueId, 'tenant', 'text', { text })
      const issue = issueOf(issueId)
      if (issue && !issue.problem_type && !looksLikeQuestion(text)) {
        dispatch({ type: 'update_issue', issueId, patch: { note: text } })
        describe(issueId, text)
      } else chat(issueId, text)
    },

    ask: chat,

    answer(issueId: string, index: number, answers: api.Answers) {
      dispatch({ type: 'patch_item', issueId, index, payload: { answered: answers } })
      followUp(issueId, { ...issueOf(issueId)?.answers, ...answers })
    },

    showPicker(issueId: string) {
      setFailed((f) => without(f, issueId))
      say(issueId, AGENT.pick)
      post(issueId, 'agent', 'pick')
    },

    pick,

    confirmAddress(issueId: string, index: number, home: Home) {
      dispatch({ type: 'set_home', home })
      dispatch({ type: 'patch_item', issueId, index, payload: { done: true, skipped: false } })
      noBuilding.current.delete(issueId)
      latest.current = { ...latest.current, home } // the follow-up below reads it before the next render
      followUp(issueId, issueOf(issueId)?.answers ?? {})
    },

    skipAddress(issueId: string, index: number) {
      noBuilding.current.add(issueId)
      dispatch({ type: 'patch_item', issueId, index, payload: { done: true, skipped: true } })
      followUp(issueId, issueOf(issueId)?.answers ?? {})
    },

    // An issue opened again after a reload that cut its quote check short: check the quotes once more.
    recheck(issueId: string) {
      const a = issueOf(issueId)?.analysis
      if (a && !explaining[issueId]) explain(issueId, a)
    },

    changeAddress(issueId: string, index: number) {
      dispatch({ type: 'patch_item', issueId, index, payload: { done: false } })
    },
  }
}

// The chat's earlier exchange for /api/ask: each tenant message with the agent reply after it.
export function turns(thread: ThreadItem[]): api.ChatTurn[] {
  const out: api.ChatTurn[] = []
  thread.forEach((t, n) => {
    const next = thread[n + 1]
    if (t.role === 'tenant' && t.kind === 'text' && next?.role === 'agent' && next.kind === 'text')
      out.push({ q: String(t.payload.text), a: String(next.payload.text) })
  })
  return out
}
