import { create } from 'zustand'

/*
 * The coach orb: a small floating companion that speaks the coach's important
 * notifications and opens a quick chat. Pages tell it what the learner is
 * looking at (context); notification sources ask it to say something.
 */

const ENABLED_KEY = 'mx_orb_enabled'
const POSITION_KEY = 'mx_orb_position'
const SAID_KEY = (userId: number) => `mx_orb_said:${userId}`
const MAX_SAID = 200

/** Something the coach says in a speech bubble. Only important coach nudges get here. */
export interface Utterance {
  /** The coach nudge id: the same nudge is never said twice. */
  nudgeId: string
  title: string
  body: string
  route: string | null
  actionLabel: string | null
}

/** Which edge the orb sits on, and how far down (0 = top, 1 = bottom of the free space). */
export interface OrbPosition {
  side: 'left' | 'right'
  y: number
}

const DEFAULT_POSITION: OrbPosition = { side: 'right', y: 1 }

function readEnabled(): boolean {
  try { return localStorage.getItem(ENABLED_KEY) !== 'false' } catch { return true }
}

/** Nudges this account has already heard, across reloads, newest first. */
function readSaid(userId: number): string[] {
  try {
    const value = JSON.parse(localStorage.getItem(SAID_KEY(userId)) || '[]')
    return Array.isArray(value) ? value.filter((id): id is string => typeof id === 'string').slice(0, MAX_SAID) : []
  } catch { return [] }
}

function writeSaid(userId: number, ids: string[]) {
  try { localStorage.setItem(SAID_KEY(userId), JSON.stringify(ids.slice(0, MAX_SAID))) } catch { /* memory only */ }
}

function readPosition(): OrbPosition {
  try {
    const value = JSON.parse(localStorage.getItem(POSITION_KEY) || 'null') as Partial<OrbPosition> | null
    if (value && (value.side === 'left' || value.side === 'right') && typeof value.y === 'number' && value.y >= 0 && value.y <= 1) {
      return { side: value.side, y: value.y }
    }
  } catch { /* fall back to the default corner */ }
  return DEFAULT_POSITION
}

interface CompanionState {
  enabled: boolean
  open: boolean
  context: string | null
  speech: Utterance | null
  /** The signed-in account; set by the orb. Nudges said to it are remembered across reloads. */
  userId: number | null
  /** Already said (the live presenter and the bell feed both report the same nudge). */
  said: string[]
  position: OrbPosition
  setUser: (id: number | null) => void
  setEnabled: (v: boolean) => void
  setOpen: (v: boolean) => void
  setContext: (v: string | null) => void
  /** Returns false when the orb is switched off, so the caller can fall back to a plain popup. */
  say: (u: Utterance) => boolean
  hush: () => void
  setPosition: (p: OrbPosition) => void
  /** Open the chat about something specific, e.g. the nudge in the bubble. */
  askAbout: (topic: string) => void
}

export const useCompanion = create<CompanionState>((set, get) => ({
  enabled: readEnabled(),
  open: false,
  context: null,
  speech: null,
  userId: null,
  said: [],
  position: readPosition(),
  // Pages own the context, so switching accounts leaves it alone; the page that set it clears it.
  setUser: id => {
    if (get().userId === id) return
    set({ userId: id, said: id === null ? [] : readSaid(id), speech: null, open: false })
  },
  setEnabled: v => {
    try { localStorage.setItem(ENABLED_KEY, String(v)) } catch { /* session only */ }
    set({ enabled: v, ...(v ? {} : { open: false, speech: null }) })
  },
  setOpen: v => set({ open: v, ...(v ? { speech: null } : {}) }),
  setContext: v => set({ context: v }),
  say: u => {
    const { enabled, said, userId } = get()
    if (!enabled) return false
    if (said.includes(u.nudgeId)) return true
    const next = [u.nudgeId, ...said].slice(0, MAX_SAID)
    if (userId !== null) writeSaid(userId, next)
    set({ speech: u, said: next })
    return true
  },
  hush: () => set({ speech: null }),
  setPosition: p => {
    try { localStorage.setItem(POSITION_KEY, JSON.stringify(p)) } catch { /* session only */ }
    set({ position: p })
  },
  askAbout: topic => set({ open: true, speech: null, context: topic }),
}))

/** Keep the orb in sync when the switch is flipped in another tab. */
export function syncCompanionAcrossTabs(): () => void {
  const onStorage = (e: StorageEvent) => {
    if (e.key === ENABLED_KEY) useCompanion.setState({ enabled: e.newValue !== 'false' })
  }
  window.addEventListener('storage', onStorage)
  return () => window.removeEventListener('storage', onStorage)
}
