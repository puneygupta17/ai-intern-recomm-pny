/**
 * A sheet from the bottom of the screen. The page behind it is dimmed, so one thing has the attention.
 * Drag its header down to close it; dragged up, it gives a little and springs back.
 */
import { useEffect, useState } from 'react'
import { Animated, Keyboard, KeyboardAvoidingView, Modal, PanResponder, Pressable, StyleSheet, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'

import { tick } from '../haptics'
import { useTheme } from '../theme'
import { motionReduced, rubberBand } from './motion'
import { Button, Txt } from './ui'

const CLOSE_AT = 96 // dp dragged down
const ENTER_FROM = 320

/** With the keyboard open, the bottom inset already contains it, and KeyboardAvoidingView makes the room. */
function useKeyboardOpen() {
  const [open, setOpen] = useState(false)
  useEffect(() => {
    const events = [Keyboard.addListener('keyboardDidShow', () => setOpen(true)), Keyboard.addListener('keyboardDidHide', () => setOpen(false))]
    return () => events.forEach((e) => e.remove())
  }, [])
  return open
}

function Panel({ title, onClose, locked, children }) {
  const { c } = useTheme()
  const insets = useSafeAreaInsets()
  const typing = useKeyboardOpen()
  const [y] = useState(() => new Animated.Value(motionReduced() ? 0 : ENTER_FROM))
  useEffect(() => {
    if (motionReduced()) return
    const enter = Animated.spring(y, { toValue: 0, bounciness: 0, speed: 20, useNativeDriver: true })
    enter.start()
    return () => enter.stop()
  }, [y])

  const settle = () => (motionReduced() ? y.setValue(0) : Animated.spring(y, { toValue: 0, bounciness: 8, useNativeDriver: true }).start())
  const drag = PanResponder.create({
    onStartShouldSetPanResponder: () => true, // the Close button is above this view and is asked first
    onMoveShouldSetPanResponder: (_event, { dx, dy }) => Math.abs(dy) > 8 && Math.abs(dy) > Math.abs(dx),
    onPanResponderMove: (_event, { dy }) => y.setValue(dy > 0 && !locked ? dy : Math.sign(dy) * rubberBand(Math.abs(dy))),
    onPanResponderRelease: (_event, { dy, vy }) => {
      if (locked || !(dy > CLOSE_AT || (dy > 0 && vy > 0.8))) return settle()
      tick()
      onClose()
    },
    onPanResponderTerminate: settle,
  })

  return (
    <Animated.View style={{ flexShrink: 1, marginTop: -24, transform: [{ translateY: y }] }}>
      <View style={[styles.sheet, { backgroundColor: c.surface, paddingBottom: typing ? 0 : insets.bottom }]}>
        <View {...drag.panHandlers}>
          <View style={[styles.handle, { backgroundColor: c.border }]} />
          <View style={styles.header}>
            <Txt size="heading" style={{ flex: 1 }}>{title}</Txt>
            <Button kind="link" title="Close" disabled={locked} onPress={onClose} />
          </View>
        </View>
        {children}
      </View>
      {/* Covers the gap under the sheet while it is pulled up */}
      <View style={[styles.below, { backgroundColor: c.surface }]} />
    </Animated.View>
  )
}

/** `locked` keeps the sheet open, for example while its request is being sent. */
export default function Sheet({ open, title, onClose, locked = false, children }) {
  const { c } = useTheme()
  const close = () => { if (!locked) onClose() }
  return (
    <Modal visible={open} transparent statusBarTranslucent navigationBarTranslucent animationType="fade" onRequestClose={close}>
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1, backgroundColor: c.scrim }}>
        {/* A tap beside the sheet closes it. Screen readers use the Close button instead. */}
        <Pressable accessible={false} style={{ flex: 1, minHeight: '16%' }} onPress={close} />
        <Panel title={title} onClose={close} locked={locked}>{children}</Panel>
      </KeyboardAvoidingView>
    </Modal>
  )
}

const styles = StyleSheet.create({
  sheet: { flexShrink: 1, borderTopLeftRadius: 24, borderTopRightRadius: 24, paddingTop: 8 },
  handle: { alignSelf: 'center', width: 40, height: 4, borderRadius: 4 },
  header: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 16, paddingTop: 8 },
  below: { position: 'absolute', top: '100%', marginTop: -4, left: 0, right: 0, height: 64 },
})
