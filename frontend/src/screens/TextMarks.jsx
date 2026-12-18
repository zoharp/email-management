import React from 'react'
import { Hint } from '../App.jsx'
import { Rich, MARKS } from '../Rich.jsx'

// Playbook → Text marks (R210): every mark summaries, key facts and briefs make, with a live example from the same code
export function TextMarks() {
  return <div className="card stack">
    <p className="cap">Text marks <Hint id="pb-marks">What the app highlights in summaries, key facts and briefs. The examples use the same code, so they look exactly as on your pages.</Hint></p>
    <div className="tblwrap"><table className="tbl marks"><thead><tr><th>Mark</th><th>What it finds</th><th>Example</th></tr></thead><tbody>
      {MARKS.map(([name, what, ex]) => <tr key={name}><td><b>{name}</b></td><td className="meta">{what}</td>
        <td><Rich text={ex} names={name === 'Names' ? ['Rakesh'] : []} /></td></tr>)}
    </tbody></table></div>
    <div className="meta">Built in: these marks cannot be changed here yet. Money and dates are written in full by the AI first (19K → 19,000).</div>
  </div>
}
