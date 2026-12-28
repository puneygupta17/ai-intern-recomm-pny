/** Tabs stay mounted, so data is loaded again when the user comes back to a screen (not on the first visit). */
import { useFocusEffect } from 'expo-router'
import { useCallback, useRef } from 'react'

export function useReloadOnFocus(reload) {
  const first = useRef(true)
  useFocusEffect(useCallback(() => {
    if (first.current) first.current = false
    else reload()
  }, [reload]))
}
