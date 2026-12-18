// Add to topic -> Create topic, in the background: the dialog closes at once, the topic is saved, then Claude writes its
// brief. A failure stays on screen (TopicJobs.jsx) with what was typed, also after a page reload. Trying again is safe:
// the server adds to a topic that already has the name.
import { useEffect, useSyncExternalStore } from 'react'
import { api } from './lib.js'

const KEY = 'om-topic-jobs'
let jobs = []; let queue = Promise.resolve(); let n = Date.now()
const subs = new Set()
try {
  jobs = JSON.parse(sessionStorage.getItem(KEY) || '[]').map((j) =>
    j.state === 'saving' ? { ...j, state: 'failed', err: 'the page was reloaded before it was confirmed' } : j)
} catch { jobs = [] }
function put(next) {
  jobs = next
  try { sessionStorage.setItem(KEY, JSON.stringify(jobs.filter((j) => ['saving', 'failed', 'nobrief'].includes(j.state)))) } catch {}
  subs.forEach((f) => f())
}
const set = (id, p) => put(jobs.map((j) => (j.id === id ? { ...j, ...p } : j)))
export const dismissJob = (id) => put(jobs.filter((j) => j.id !== id))
export const useTopicJobs = () => useSyncExternalStore((f) => { subs.add(f); return () => subs.delete(f) }, () => jobs)

// Runs `reload` when a topic created in the background got this conversation.
export function useTopicAdded(thread, reload) {
  useEffect(() => {
    const f = (e) => { if (thread && e.detail === thread) Promise.resolve(reload()).catch(() => {}) }
    window.addEventListener('om-topic', f); return () => window.removeEventListener('om-topic', f)
  })
}

async function send(path, body, ms) {
  const c = new AbortController(); const t = setTimeout(() => c.abort(), ms)
  try { return await api(path, { method: 'POST', body, signal: c.signal }) }
  catch (e) { throw e.name === 'AbortError' ? new Error('no answer from the app') : e.name === 'TypeError' ? new Error('the app could not be reached') : e }
  finally { clearTimeout(t) }
}

// form: { thread, subject, title, words, cat, icon }
export function createTopic(form) {
  const id = ++n
  put([...jobs, { id, form, state: 'saving' }])
  queue = queue.then(() => run(id, form))      // one after the other: two creates of one name never race
}
async function run(id, f) {
  let r
  try {
    r = await send('/topics/learn', { title: f.title.trim(), query: f.words, category: f.cat, icon: f.icon || '', threads: [f.thread], add_if_exists: true, use_ai: false }, 60000)
  } catch (e) { return set(id, { state: 'failed', err: e.message }) }
  set(id, { state: 'added', topic: { key: r.topic.key, title: r.topic.title }, existed: !!r.existed })
  window.dispatchEvent(new CustomEvent('om-topic', { detail: f.thread }))
  setTimeout(() => { if (jobs.find((j) => j.id === id)?.state === 'added') dismissJob(id) }, 8000)
  if (r.existed) return
  send('/topics/brief', { id: r.topic.id }, 600000).catch((e) => put([...jobs.filter((j) => j.id !== id),
    { id, form: f, topic: { key: r.topic.key, title: r.topic.title }, state: 'nobrief', err: e.message }]))
}
