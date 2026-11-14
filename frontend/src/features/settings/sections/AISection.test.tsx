import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { ProviderCard } from './AISection'
import type { AIProvider } from '../../../services/aiSettingsApi'

const api = vi.hoisted(() => ({
  testProvider: vi.fn(),
  updateProvider: vi.fn(),
}))

vi.mock('../../../services/aiSettingsApi', async importOriginal => {
  const actual = await importOriginal<typeof import('../../../services/aiSettingsApi')>()
  return {
    ...actual,
    testProvider: api.testProvider,
    updateProvider: api.updateProvider,
  }
})

function provider(): AIProvider {
  return {
    provider_name: 'deepseek',
    display_name: 'DeepSeek',
    api_protocol: 'chat_completions',
    api_key_masked: '',
    base_url: 'https://api.deepseek.com/v1',
    model: 'deepseek-v4.1-flash',
    available_models: ['deepseek-v4.1-flash'],
    max_context_tokens: null,
    max_output_tokens: null,
    input_price_per_million: null,
    output_price_per_million: null,
    is_active: false,
    enabled: true,
  }
}

let host: HTMLDivElement
let root: Root

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true })
  vi.clearAllMocks()
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
})

afterEach(() => {
  act(() => root.unmount())
  host.remove()
  document.querySelectorAll('[data-radix-portal]').forEach(node => node.remove())
})

async function setInput(id: string, value: string) {
  const input = document.getElementById(id) as HTMLInputElement
  expect(input).toBeTruthy()
  await act(async () => {
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set
    setter?.call(input, value)
    input.dispatchEvent(new Event('input', { bubbles: true }))
    input.dispatchEvent(new Event('change', { bubbles: true }))
  })
}

async function clickButton(label: string) {
  const button = [...document.body.querySelectorAll('button')].find(
    item => item.textContent?.includes(label),
  ) as HTMLButtonElement | undefined
  expect(button, 'missing button ' + label).toBeTruthy()
  await act(async () => {
    button!.click()
    await Promise.resolve()
    await Promise.resolve()
  })
}

it('persists the exact provider config after a successful connection test', async () => {
  const current = provider()
  const saved = { ...current, api_key_masked: 'sk-****1234' }
  api.testProvider.mockResolvedValue({
    success: true,
    message: 'chat_completions 连接成功！模型回复：ok',
    capability: 'chat',
    provider_name: 'deepseek',
    model: 'deepseek-v4.1-flash',
  })
  api.updateProvider.mockResolvedValue(saved)
  const onSaved = vi.fn().mockResolvedValue(undefined)

  await act(async () => {
    root.render(
      <ProviderCard
        provider={current}
        open
        onToggle={vi.fn()}
        onSaved={onSaved}
      />,
    )
  })

  await setInput('key-deepseek', 'sk-user-owned-test-key')

  // ModelTools selects the provider default model in an effect.
  await act(async () => {
    await Promise.resolve()
  })
  await clickButton('测试模型')

  expect(api.testProvider).toHaveBeenCalledWith('deepseek', expect.objectContaining({
    api_key: 'sk-user-owned-test-key',
    api_protocol: 'chat_completions',
    base_url: 'https://api.deepseek.com/v1',
    model: 'deepseek-v4.1-flash',
  }))
  expect(api.updateProvider).toHaveBeenCalledWith('deepseek', expect.objectContaining({
    api_key: 'sk-user-owned-test-key',
    api_protocol: 'chat_completions',
    base_url: 'https://api.deepseek.com/v1',
    model: 'deepseek-v4.1-flash',
    available_models: ['deepseek-v4.1-flash'],
  }))
  expect(api.testProvider.mock.invocationCallOrder[0]).toBeLessThan(
    api.updateProvider.mock.invocationCallOrder[0],
  )
  expect(onSaved).toHaveBeenCalledWith(expect.objectContaining({
    providerName: 'deepseek',
    model: 'deepseek-v4.1-flash',
  }))
  expect(document.body.textContent).toContain('配置已保存，可直接用于实际对话。')
})

it('does not save an invalid configuration when the connection test fails', async () => {
  api.testProvider.mockResolvedValue({
    success: false,
    message: 'Chat 连接失败：unauthorized',
    capability: 'chat',
    provider_name: 'deepseek',
    model: 'deepseek-v4.1-flash',
  })
  const onSaved = vi.fn()

  await act(async () => {
    root.render(
      <ProviderCard
        provider={provider()}
        open
        onToggle={vi.fn()}
        onSaved={onSaved}
      />,
    )
  })
  await setInput('key-deepseek', 'sk-invalid')
  await act(async () => {
    await Promise.resolve()
  })
  await clickButton('测试模型')

  expect(api.updateProvider).not.toHaveBeenCalled()
  expect(onSaved).not.toHaveBeenCalled()
  expect(document.body.textContent).toContain('Chat 连接失败：unauthorized')
})
