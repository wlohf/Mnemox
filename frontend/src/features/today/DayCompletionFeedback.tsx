import { useEffect, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useAuthStore } from '../../stores/authStore'
import { captureApiSession } from '../../services/sessionScope'
import { claimDayCompletion, dayProgressKey, getDayProgress, TASK_COMPLETED_EVENT, type DayProgress } from '../../services/dailyFeedbackApi'
import { DayCompleteDialog } from './DayCompleteDialog'
import { ReviewReminderDelivery } from '../notifications/ReviewReminderDelivery'

/** Mounted once in the signed-in shell. Only completion mutations can ask for a claim. */
export function DayCompletionFeedback() {
  const userId = useAuthStore(state => state.user?.id)
  const qc = useQueryClient()
  const [progress, setProgress] = useState<DayProgress | null>(null)
  const [visible, setVisible] = useState(false)
  useEffect(() => { setProgress(null); setVisible(false) }, [userId])
  useEffect(() => {
    if (!progress) { setVisible(false); return }
    // Let learners finish reading or acting on their current feedback first.
    const observer = new MutationObserver(() => showWhenReady())
    const showWhenReady = () => {
      if (document.querySelector('[role="dialog"], [role="alertdialog"]')) return
      observer.disconnect()
      setVisible(true)
    }
    observer.observe(document.body, { childList: true, subtree: true })
    showWhenReady()
    return () => observer.disconnect()
  }, [progress])
  useEffect(() => {
    let busy = false
    let requested = false
    let active = true
    const completed = async () => {
      if (!userId || !active) return
      requested = true
      if (busy) return
      busy = true
      const scope = captureApiSession()
      try {
        // A second task may complete while the first GET is in flight.
        // Coalesce another pass so the final transition is never dropped.
        while (requested && active) {
          requested = false
          const current = await getDayProgress()
          scope.assertActive()
          if (!active) return
          qc.setQueryData([...dayProgressKey, 'today'], current)
          if (!current.completion_ready || current.tasks_total < 1 || current.tasks_done !== current.tasks_total) continue
          const result = await claimDayCompletion(current.day)
          scope.assertActive()
          if (active && result.claimed && result.progress) setProgress(result.progress)
        }
      } catch {
        // A lost claim response intentionally remains at-most-once. Never
        // retry on mount or infer success from local task/cache state.
        if (active) void qc.invalidateQueries({ queryKey: dayProgressKey })
      } finally { busy = false }
    }
    window.addEventListener(TASK_COMPLETED_EVENT, completed)
    return () => { active = false; window.removeEventListener(TASK_COMPLETED_EVENT, completed) }
  }, [userId, qc])
  return <><ReviewReminderDelivery /><DayCompleteDialog progress={visible ? progress : null} onClose={() => setProgress(null)} /></>
}
