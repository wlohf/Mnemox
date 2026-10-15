import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuthStore } from '../../stores/authStore'
import { getCoachPreferences, type CoachPreferences } from '../../services/coachApi'
import { listNotifications, type UserNotification } from '../../services/notificationApi'
import { captureApiSession } from '../../services/sessionScope'
import { isDesktopCoachNotificationAvailable, showDesktopCoachNotification } from '../../services/desktopCoach'

function browserAllowed() {
  return localStorage.getItem('sys_notif') !== 'false'
    && 'Notification' in window && Notification.permission === 'granted'
}

function quietNow(preferences: CoachPreferences, now: Date) {
  const start = preferences.quiet_hours_start
  const end = preferences.quiet_hours_end
  if (!start || !end || start === end) return false
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: preferences.time_zone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  }).formatToParts(now)
  const clock = parts.find(p => p.type === 'hour')!.value + ':' + parts.find(p => p.type === 'minute')!.value
  return start < end ? start <= clock && clock < end : clock >= start || clock < end
}

/** Delivery cache avoids redisplaying the same persisted bell entry on this device. */
export async function deliverReviewReminder(item: UserNotification, userId: number,
  preferences: CoachPreferences, openReview: () => void, now = new Date()): Promise<boolean> {
  if (item.kind !== 'review' || item.read || !preferences.review_reminder_enabled || quietNow(preferences, now)) return false
  const age = now.getTime() - Date.parse(item.created_at)
  if (!Number.isFinite(age) || age < 0 || age >= 60 * 60_000) return false
  const desktop = preferences.desktop_notifications_enabled && isDesktopCoachNotificationAvailable()
  if (!desktop && !browserAllowed()) return false
  const key = 'mx_review_delivery:' + userId
  if (localStorage.getItem(key) === String(item.id)) return false
  // Reserve before asynchronous bridge delivery; persistent notification stays
  // in the bell even if the app closes at this moment.
  localStorage.setItem(key, String(item.id))
  if (desktop && await showDesktopCoachNotification({
    id: 'review:' + item.id, title: item.title, body: item.body, route: '/review',
  })) return true
  if (!browserAllowed()) return false
  const notification = new Notification(item.title, { body: item.body, tag: 'review:' + userId + ':' + item.id })
  notification.onclick = () => { window.focus(); openReview(); notification.close() }
  return true
}

/** Runs only while the app can receive notifications; no permission prompt or Web Push claim. */
export function ReviewReminderDelivery() {
  const userId = useAuthStore(state => state.user?.id)
  const navigate = useNavigate()
  useEffect(() => {
    if (!userId) return
    const scope = captureApiSession()
    let active = true
    let busy = false
    const check = async () => {
      if (!active || busy || (!isDesktopCoachNotificationAvailable() && !browserAllowed())) return
      busy = true
      try {
        const preferences = await getCoachPreferences()
        scope.assertActive()
        if (!active || !preferences?.review_reminder_enabled) return
        const page = await listNotifications({ unreadOnly: true, limit: 20 }, scope.signal, scope)
        scope.assertActive()
        if (!active) return
        const latest = page.items.find(item => item.kind === 'review')
        if (latest) await deliverReviewReminder(latest, userId, preferences, () => navigate('/review'))
      } catch {
        // The server's bell entry remains available; a later visible poll retries.
      } finally { busy = false }
    }
    void check()
    const timer = window.setInterval(() => void check(), 60_000)
    window.addEventListener('focus', check)
    return () => { active = false; window.clearInterval(timer); window.removeEventListener('focus', check) }
  }, [userId, navigate])
  return null
}
