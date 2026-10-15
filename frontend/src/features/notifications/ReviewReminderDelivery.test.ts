import { beforeEach, expect, it, vi } from 'vitest'
import type { CoachPreferences } from '../../services/coachApi'
import type { UserNotification } from '../../services/notificationApi'
import { deliverReviewReminder } from './ReviewReminderDelivery'

const bridge = vi.hoisted(() => ({ isDesktopCoachNotificationAvailable: vi.fn(), showDesktopCoachNotification: vi.fn() }))
vi.mock('../../services/desktopCoach', () => bridge)
const notify = vi.fn()
const now = new Date('2026-10-15T12:05:00Z')
const item = { id: 4, kind: 'review', read: false, title: '2 reviews', body: 'Recall before bed',
  created_at: '2026-10-15T12:04:00Z' } as UserNotification
const preferences = { review_reminder_enabled: true, proactive_enabled: false, enabled: false,
  desktop_notifications_enabled: false, time_zone: 'Asia/Shanghai' } as CoachPreferences

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  bridge.isDesktopCoachNotificationAvailable.mockReturnValue(false)
  class FakeNotification {
    static permission = 'granted'
    onclick: (() => void) | null = null
    constructor(title: string, options: unknown) { notify(title, options) }
    close() {}
  }
  vi.stubGlobal('Notification', FakeNotification)
})
it('delivers granted browser reminders independently of proactive coaching and deduplicates', async () => {
  expect(await deliverReviewReminder(item, 1, preferences, vi.fn(), now)).toBe(true)
  expect(await deliverReviewReminder(item, 1, preferences, vi.fn(), now)).toBe(false)
  expect(notify).toHaveBeenCalledTimes(1)
})
it('respects current quiet hours and disabled reminder', async () => {
  expect(await deliverReviewReminder(item, 1, { ...preferences, quiet_hours_start: '20:00', quiet_hours_end: '08:00' }, vi.fn(), now)).toBe(false)
  expect(await deliverReviewReminder(item, 1, { ...preferences, review_reminder_enabled: false }, vi.fn(), now)).toBe(false)
  expect(notify).not.toHaveBeenCalled()
})
it('does not replay old reminders or request permission', async () => {
  expect(await deliverReviewReminder({ ...item, created_at: '2026-10-14T12:04:00Z' }, 1, preferences, vi.fn(), now)).toBe(false)
  Object.defineProperty(Notification, 'permission', { value: 'default', configurable: true })
  expect(await deliverReviewReminder(item, 1, preferences, vi.fn(), now)).toBe(false)
  expect(notify).not.toHaveBeenCalled()
})
it('uses desktop bridge when enabled without requiring proactive', async () => {
  bridge.isDesktopCoachNotificationAvailable.mockReturnValue(true)
  bridge.showDesktopCoachNotification.mockResolvedValue(true)
  expect(await deliverReviewReminder(item, 1, { ...preferences, desktop_notifications_enabled: true }, vi.fn(), now)).toBe(true)
  expect(bridge.showDesktopCoachNotification).toHaveBeenCalledWith(expect.objectContaining({ route: '/review' }))
  expect(notify).not.toHaveBeenCalled()
})
