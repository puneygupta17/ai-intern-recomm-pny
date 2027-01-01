/** A field that opens a list to choose one value from. options: [{ value, label }] */
import { useState } from 'react'
import { FlatList, Modal, Pressable, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'

import { useTheme } from '../theme'
import Icon from './Icon'
import { Button, Txt } from './ui'

export default function Select({ label, value, options, onChange, empty = 'Any', disabled }) {
  const { c } = useTheme()
  const insets = useSafeAreaInsets()
  const [open, setOpen] = useState(false)
  const rows = empty == null ? options : [{ value: null, label: empty }, ...options]
  const current = rows.find((o) => o.value === (value ?? null))?.label ?? empty
  return (
    <View style={{ gap: 8 }}>
      <Txt size="small" bold>{label}</Txt>
      <Pressable accessibilityRole="button" accessibilityLabel={`${label}: ${current}`} accessibilityHint="Opens a list" disabled={disabled} onPress={() => setOpen(true)}
        style={{ minHeight: 48, borderWidth: 1, borderColor: c.border, backgroundColor: c.inner, borderRadius: 16, paddingHorizontal: 16, gap: 8, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
        <Txt numberOfLines={1} style={{ flex: 1 }}>{current}</Txt>
        <Icon name="down" size={16} color={c.muted} />
      </Pressable>
      <Modal visible={open} transparent statusBarTranslucent navigationBarTranslucent animationType="fade" onRequestClose={() => setOpen(false)}>
        {/* A tap beside the sheet closes it. Screen readers use the Close button instead. */}
        <Pressable accessible={false} style={{ flex: 1, minHeight: '24%', backgroundColor: c.scrim }} onPress={() => setOpen(false)} />
        <View style={{ flexShrink: 1, backgroundColor: c.surface, borderTopLeftRadius: 24, borderTopRightRadius: 24, marginTop: -24, paddingTop: 16, paddingBottom: insets.bottom }}>
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', paddingHorizontal: 16 }}>
            <Txt size="heading" style={{ flex: 1 }}>{label}</Txt>
            <Button kind="link" title="Close" onPress={() => setOpen(false)} />
          </View>
          <FlatList data={rows} keyExtractor={(o) => String(o.value)} renderItem={({ item }) => {
            const selected = item.value === (value ?? null)
            return (
              <Pressable accessibilityRole="radio" accessibilityState={{ checked: selected }} onPress={() => { onChange(item.value); setOpen(false) }}
                style={{ minHeight: 56, paddingHorizontal: 16, paddingVertical: 8, justifyContent: 'center', borderTopWidth: 1, borderColor: c.line, backgroundColor: selected ? c.tint : c.surface }}>
                <Txt bold={selected}>{selected ? '✓ ' : ''}{item.label}</Txt>
              </Pressable>
            )
          }} />
        </View>
      </Modal>
    </View>
  )
}
