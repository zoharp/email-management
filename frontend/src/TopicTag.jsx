import React from 'react'
import { go } from './App.jsx'

// A topic's label. The color follows the topic's id, so it is the same on every card and survives a rename.
export function TopicTag({ t }) {
  return <button className={'tag topic tc' + (t.id % 8)} title={'Topic: ' + t.title + ' (open)'} onClick={(e) => { e.stopPropagation(); go('/topic/' + t.key) }}>{t.title}</button>
}
