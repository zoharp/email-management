import React, { useState } from 'react'
import { dismissJob, useTopicJobs } from './topicJobs.js'
import { ActionToasts } from './ActionJobs.jsx'
import { go } from './nav.jsx'
import { AddToTopic } from './screens/Topics.jsx'

// Messages of topics being created in the background, on every screen. Click a failed one: the dialog, as you filled it.
export function TopicJobs() {
  const jobs = useTopicJobs(); const [retry, setRetry] = useState(null)
  return <>
    <div className="toasts" aria-live="polite"><ActionToasts />{jobs.map((j) => {
      const open = () => { dismissJob(j.id); go('/topic/' + j.topic.key) }
      return <div key={j.id} className={'toast ' + ({ failed: 'err', nobrief: 'warnbox', added: 'ok' }[j.state] || 'busy')}>
        {j.state === 'saving' && <><span className="spin" aria-hidden="true" /><span>Creating topic “{j.form.title}”…</span></>}
        {j.state === 'failed' && <button className="toastbtn" onClick={() => setRetry(j)}><b>Topic “{j.form.title}” was not created</b>: {j.err}. <u>Click to go back and try again</u></button>}
        {j.state === 'added' && <button className="toastbtn" onClick={open}>Added to <u>{j.topic.title}</u></button>}
        {j.state === 'nobrief' && <button className="toastbtn" onClick={open}><b>Topic “{j.topic.title}” was created, without its AI brief</b>: {j.err}. <u>Open the topic and click Learn again</u></button>}
        {j.state !== 'saving' && <button className="toastx" aria-label="Dismiss message" onClick={() => dismissJob(j.id)}>✕</button>}
      </div>
    })}</div>
    {retry && <AddToTopic thread={retry.form.thread} subject={retry.form.subject} initial={retry.form} onClose={() => setRetry(null)}
      onCreate={() => dismissJob(retry.id)} onDone={() => { dismissJob(retry.id); setRetry(null) }} />}
  </>
}
