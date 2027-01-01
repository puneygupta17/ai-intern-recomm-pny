/** A field that opens a list to choose one value from. A long list can be searched. options: [{ value, label }] */
import { useState } from 'react'
import { FlatList, Pressable, View } from 'react-native'

import { useTheme } from '../theme'
import { matching } from '../utils/suggest'
import Icon from './Icon'
import Sheet from './Sheet'
import { Field, Txt } from './ui'

const LONG = 10

export default function Select({ label, value, options, onChange, empty = 'Any', disabled }) {
  const { c } = useTheme()
  const [open, setOpen] = useState(false)
  const [find, setFind] = useState('')
  const rows = empty == null ? options : [{ value: null, label: empty }, ...options]
  const current = rows.find((o) => o.value === (value ?? null))?.label ?? empty
  const shown = find.trim() ? matching(options, find) : rows
  const close = () => {
    setOpen(false)
    setFind('')
  }
  return (
    <View style={{ gap: 8 }}>
      <Txt size="small" bold>{label}</Txt>
      <Pressable accessibilityRole="button" accessibilityLabel={`${label}: ${current}`} accessibilityHint="Opens a list" disabled={disabled} onPress={() => setOpen(true)}
        style={{ minHeight: 48, borderWidth: 1, borderColor: c.border, backgroundColor: c.inner, borderRadius: 16, paddingHorizontal: 16, gap: 8, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
        <Txt numberOfLines={1} style={{ flex: 1 }}>{current}</Txt>
        <Icon name="down" size={16} color={c.muted} />
      </Pressable>
      <Sheet open={open} title={label} onClose={close}>
        {options.length >= LONG && (
          <View style={{ paddingHorizontal: 16, paddingBottom: 16 }}>
            <Field label={`Find in ${label.toLowerCase()}`} placeholder="Type a few letters…" value={find} onChangeText={setFind} autoCorrect={false} />
          </View>
        )}
        <FlatList data={shown} keyboardShouldPersistTaps="handled" keyExtractor={(o) => String(o.value)}
          ListEmptyComponent={<Txt colour="muted" style={{ padding: 16 }}>Nothing matches “{find.trim()}”.</Txt>}
          renderItem={({ item }) => {
            const selected = item.value === (value ?? null)
            return (
              <Pressable accessibilityRole="radio" accessibilityState={{ checked: selected }} onPress={() => { onChange(item.value); close() }}
                style={{ minHeight: 56, paddingHorizontal: 16, paddingVertical: 8, justifyContent: 'center', borderTopWidth: 1, borderColor: c.line, backgroundColor: selected ? c.tint : c.surface }}>
                <Txt bold={selected}>{selected ? '✓ ' : ''}{item.label}</Txt>
              </Pressable>
            )
          }} />
      </Sheet>
    </View>
  )
}
