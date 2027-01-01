/**
 * What is around every screen: the glass bars floating over it.
 *
 * Only the bars blur, because only they have content moving beneath them. Cards lie on a plain background, so a
 * translucent fill looks the same there and costs nothing while scrolling.
 */
import { BlurTargetView, BlurView } from 'expo-blur'
import { useRef } from 'react'
import { Pressable, StyleSheet, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'

import { useTheme } from '../theme'
import Icon from './Icon'
import { FrameInsets, Txt } from './ui'

const HEADER = 56
export const TAB_BAR = { height: 64, margin: 16, gap: 8 }

/** `onBack` adds a header with a back button; `tabs` leaves room for the tab bar and draws the glass beneath it. */
export default function Frame({ title, onBack, tabs = false, children }) {
  const { c, isDark } = useTheme()
  const safe = useSafeAreaInsets()
  const behind = useRef(null)
  const top = safe.top + (onBack ? HEADER : 0)
  const bottom = safe.bottom + (tabs ? TAB_BAR.height + TAB_BAR.gap : 0)
  const blur = { blurTarget: behind, blurMethod: 'dimezisBlurViewSdk31Plus', intensity: 64, tint: isDark ? 'dark' : 'light' }

  return (
    <View style={{ flex: 1, backgroundColor: c.page }}>
      <BlurTargetView ref={behind} style={{ flex: 1 }}>
        {/* The bars blur only the children of the target, so the background must be one of them: without it they turn grey. */}
        <View style={{ flex: 1, backgroundColor: c.page }}>
          <FrameInsets.Provider value={{ top, bottom }}>{children}</FrameInsets.Provider>
        </View>
      </BlurTargetView>

      {/* Without a title this is only the strip under the clock: a lighter blur, without a fill. */}
      <BlurView {...blur} intensity={onBack ? 64 : 24} style={[styles.header, { height: top }]}>
        <View style={{ flex: 1, paddingTop: safe.top, backgroundColor: onBack ? c.bar : 'transparent', flexDirection: 'row', alignItems: 'center', gap: 8, paddingHorizontal: 8 }}>
          {onBack && (
            <>
              <Pressable accessibilityRole="button" accessibilityLabel="Back" onPress={onBack} style={styles.back}>
                <Icon name="back" color={c.link} />
              </Pressable>
              <Txt size="heading" numberOfLines={1} style={{ flex: 1 }}>{title}</Txt>
            </>
          )}
        </View>
      </BlurView>

      {tabs && (
        // Content fades out towards the bottom edge instead of showing below the bar
        <View pointerEvents="none" style={[styles.fade, { height: bottom, experimental_backgroundImage: `linear-gradient(to bottom, ${c.page}00 0%, ${c.page} 88%)` }]} />
      )}
      {tabs && (
        <View pointerEvents="none" style={[styles.tabs, { bottom: safe.bottom + TAB_BAR.gap, boxShadow: c.shadow }]}>
          <BlurView {...blur} style={styles.pill}>
            <View style={[styles.pill, { backgroundColor: c.bar, borderWidth: 1, borderColor: c.edge }]} />
          </BlurView>
        </View>
      )}
    </View>
  )
}

const styles = StyleSheet.create({
  header: { position: 'absolute', top: 0, left: 0, right: 0, overflow: 'hidden' },
  back: { width: 48, height: 48, alignItems: 'center', justifyContent: 'center' },
  fade: { position: 'absolute', left: 0, right: 0, bottom: 0 },
  tabs: { position: 'absolute', left: TAB_BAR.margin, right: TAB_BAR.margin, height: TAB_BAR.height, borderRadius: 32 },
  pill: { flex: 1, borderRadius: 32, overflow: 'hidden' },
})
