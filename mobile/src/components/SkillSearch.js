/** Find a skill in the dictionary (FR-S-04). Aliases such as "reactjs" resolve to the official name. */
import { useEffect, useState } from 'react'
import { View } from 'react-native'

import api from '../api/client'
import { Button, Field, Txt } from './ui'

export default function SkillSearch({ label, exclude = [], onAdd, disabled }) {
  const [query, setQuery] = useState('')
  const [found, setFound] = useState({ q: '', items: [] })
  const q = query.trim()

  useEffect(() => {
    if (!q) return
    const controller = new AbortController()
    const timer = setTimeout(() => {
      api.get('/skills', { params: { q, size: 8 }, signal: controller.signal })
        .then(({ data }) => setFound({ q, items: data.items }))
        .catch(() => {})
    }, 250) // wait for a pause in typing
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [q])

  const shown = q ? found.items.filter((s) => !exclude.includes(s.id)) : []
  return (
    <View style={{ gap: 4 }}>
      <Field label={label} placeholder="Type a skill…" value={query} onChangeText={setQuery} autoCorrect={false} />
      {shown.map((s) => (
        <Button key={s.id} kind="link" title={`+ ${s.name}`} accessibilityLabel={`Add ${s.name}`} disabled={disabled} style={{ alignItems: 'flex-start' }}
          onPress={() => { onAdd(s); setQuery('') }} />
      ))}
      {q !== '' && found.q === q && shown.length === 0 && <Txt size="small" colour="muted">No match, or already added.</Txt>}
    </View>
  )
}
