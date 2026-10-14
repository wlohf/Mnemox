import { useState } from 'react'
import { Badge, Button, Dialog, Field, Input, Notice, toast } from '../../../ui'
import { useAuthStore } from '../../../stores/authStore'
import { changePassword, changeEmail, sendVerificationEmail, cancelPendingEmail, getMe } from '../../../services/authApi'
import { clearSavedLogin } from '../../../services/desktopAuth'
import { getApiErrorMessage } from '../../../services/apiClient'
import { formatStamp } from '../../../lib/dates'
import { tr, trf } from '../../../i18n'
import { usePublicConfig } from '../../../app/useSourceCodeUrl'
import { Group, Row, Rows } from '../SettingsDialog'

export function AccountSection() {
  const user = useAuthStore(st => st.user)
  const publicConfig = usePublicConfig()
  const emailEnabled = publicConfig.data?.email_enabled === true
  const logout = useAuthStore(st => st.logout)
  const [editing, setEditing] = useState(false)
  const [emailEditing, setEmailEditing] = useState(false)
  const [newEmail, setNewEmail] = useState('')
  const [emailPassword, setEmailPassword] = useState('')
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [mailBusy, setMailBusy] = useState(false)

  const reloadAccount = async () => {
    const fresh = await getMe()
    if (fresh) useAuthStore.setState({ user: fresh })
  }

  const resendVerification = async () => {
    setMailBusy(true)
    try {
      await sendVerificationEmail()
      toast.success(tr('验证邮件已发送，请检查邮箱。'))
      await reloadAccount()
    } catch (e) {
      toast.error(getApiErrorMessage(e, '无法发送验证邮件'))
    } finally { setMailBusy(false) }
  }

  const stopPendingEmail = async () => {
    setMailBusy(true)
    try {
      await cancelPendingEmail()
      await reloadAccount()
      toast.success(tr('已取消邮箱修改'))
    } catch (e) {
      toast.error(getApiErrorMessage(e, '无法取消邮箱修改'))
    } finally { setMailBusy(false) }
  }


  const close = () => {
    setEditing(false)
    setCurrent('')
    setNext('')
    setConfirm('')
    setError('')
  }

  const saveEmail = async () => {
    setError('')
    setSaving(true)
    try {
      const result = await changeEmail(emailPassword, newEmail)
      useAuthStore.setState({ user: result.user })
      if (result.status === 'changed') {
        toast.success(tr('邮箱已修改'))
      } else {
        toast.success(trf('验证邮件已发到 {0}。点击邮件里的链接后，新邮箱才会生效。', [newEmail.trim()]))
      }
      setEmailEditing(false)
      setNewEmail('')
      setEmailPassword('')
    } catch (e) {
      setError(getApiErrorMessage(e, '修改邮箱失败'))
    } finally { setSaving(false) }
  }

  const savePassword = async () => {
    setError('')
    if (next.length < 12) { setError(tr('密码至少 12 位')); return }
    if (next !== confirm) { setError(tr('两次输入的密码不一致')); return }
    setSaving(true)
    try {
      await changePassword(current, next)
      await clearSavedLogin()
      toast.success(tr('密码已修改'))
      close()
    } catch (e) {
      setError(getApiErrorMessage(e, '修改密码失败'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <Group title={tr('基本信息')}>
        <Rows>
          <Row label={tr('用户名')} hint={tr('用户名用于登录，暂不支持修改。')}>
            <span>{user?.username} {user?.is_admin && <Badge>{tr('管理员')}</Badge>}</span>
          </Row>
          <Row label={tr('邮箱')}>
            <span>{user?.email} {emailEnabled &&
              <Badge>{tr(user?.email_verified ? '已验证' : '未验证')}</Badge>}</span>
            <Button size="sm" onClick={() => { setError(''); setEmailEditing(true) }}>{tr('修改')}</Button>
          </Row>
          {emailEnabled && !user?.email_verified && !user?.pending_email && (
            <Row label={tr('验证邮箱')} hint={tr('邮箱还没有验证。验证后可以用邮件找回密码。')}>
              <Button size="sm" loading={mailBusy} onClick={() => void resendVerification()}>{tr('发送验证邮件')}</Button>
            </Row>
          )}
          {emailEnabled && user?.pending_email && (
            <Row label={trf('待验证：{0}', [user.pending_email])}
              hint={tr('点击新邮箱收到的链接，确认后才会更新。')}>
              <Button size="sm" loading={mailBusy} onClick={() => void resendVerification()}>{tr('重新发送')}</Button>
              <Button size="sm" variant="ghost" disabled={mailBusy} onClick={() => void stopPendingEmail()}>{tr('取消')}</Button>
            </Row>
          )}
          <Row label={tr('注册时间')}>{user?.created_at ? formatStamp(user.created_at) : '—'}</Row>
          <Row label={tr('最近登录')}>{user?.last_login_at ? formatStamp(user.last_login_at) : tr('从未登录')}</Row>
        </Rows>
      </Group>
      <Group title={tr('密码')}>
        <Rows>
          <Row label={tr('修改密码')} hint={tr('修改后其他设备需要重新登录，当前设备保持登录。')}>
            <Button size="sm" onClick={() => setEditing(true)}>{tr('修改密码')}</Button>
          </Row>
        </Rows>
      </Group>
      <Group title={tr('登录设备')}>
        <Rows>
          <Row label={tr('退出所有设备')} hint={tr('所有设备的登录状态都会失效，包括当前设备。')}>
            <Button size="sm" variant="danger" onClick={() => {
              if (window.confirm(tr('确定退出所有设备？所有设备的登录状态都会失效。'))) {
                logout({ allDevices: true })
              }
            }}>{tr('退出所有设备')}</Button>
          </Row>
        </Rows>
      </Group>
      <Dialog open={emailEditing} onOpenChange={v => !v && setEmailEditing(false)} title={tr('修改邮箱')}
        description={tr(emailEnabled ? '新邮箱验证完成后才会生效。' : '未配置邮件服务时，新邮箱会直接生效。')}
        footer={<>
          <Button onClick={() => setEmailEditing(false)}>{tr('取消')}</Button>
          <Button variant="primary" loading={saving} onClick={() => void saveEmail()}>{tr('保存')}</Button>
        </>}>
        <div style={{ display: 'grid', gap: 12 }}>
          <Field label={tr('新邮箱')} htmlFor="account-new-email">
            <Input id="account-new-email" type="email" autoComplete="email" value={newEmail} onChange={e => setNewEmail(e.target.value)} />
          </Field>
          <Field label={tr('当前密码')} htmlFor="account-email-password">
            <Input id="account-email-password" type="password" autoComplete="current-password" value={emailPassword} onChange={e => setEmailPassword(e.target.value)} />
          </Field>
          {error && <Notice role="alert" tone="danger">{error}</Notice>}
        </div>
      </Dialog>
      <Dialog open={editing} onOpenChange={v => !v && close()} title={tr('修改密码')}
        description={tr('保存后其他设备需要重新登录。')} footer={
          <>
            <Button onClick={close}>{tr('取消')}</Button>
            <Button variant="primary" loading={saving} onClick={() => void savePassword()}>{tr('保存')}</Button>
          </>
        }>
        <div style={{ display: 'grid', gap: 12 }}>
          <Field label={tr('当前密码')} htmlFor="account-current">
            <Input id="account-current" type="password" autoComplete="current-password" value={current} onChange={e => setCurrent(e.target.value)} />
          </Field>
          <Field label={tr('新密码')} htmlFor="account-next" hint={tr('至少 12 位，不要包含用户名。')}>
            <Input id="account-next" type="password" autoComplete="new-password" value={next} onChange={e => setNext(e.target.value)} />
          </Field>
          <Field label={tr('确认新密码')} htmlFor="account-confirm">
            <Input id="account-confirm" type="password" autoComplete="new-password" value={confirm} onChange={e => setConfirm(e.target.value)} />
          </Field>
          {error && <Notice role="alert" tone="danger">{error}</Notice>}
        </div>
      </Dialog>
    </>
  )
}
