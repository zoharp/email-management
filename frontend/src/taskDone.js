// Task "Move to Handled when done" (R154): the user's Done click on a task with the box ticked moves the conversation's
// Inbox mail to 0. Handled. Same preview → confirm token → guard path as Review, run in the background (actionJobs.js),
// so a problem shows in the action window and Done can be undone there. The task is saved Done either way.
import { post } from './lib.js'
import { runActions } from './actionJobs.js'

// Returns null when started or nothing to move, else why not (shown under the task)
export async function moveTaskThread(gid) {
  if (!gid) return 'this task has no email'
  try {
    const p = await post('/actions/preview', { items: [{ gmail_thread_id: gid, action: 'handled', eligible_message_id: null }] })
    if (!p.items[0]?.targets?.length) return null          // nothing in the Inbox any more
    runActions(p, {}, {})
    return null
  } catch (e) { return e.message || 'no answer from the app' }
}

// Patch a task; when it becomes Done and its box is ticked, move its email too.
export async function saveTask(patch, k, gid, field, v) {
  await patch('/tasks/' + k.id, { [field]: v })
  if (field === 'status' && v === 'Done' && k.status !== 'Done' && k.move_handled && gid) {
    const why = await moveTaskThread(gid)
    if (why) throw new Error('Task done, but the email was not moved to Handled: ' + why)
  }
}
