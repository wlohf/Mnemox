import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { Simulate } from 'react-dom/test-utils'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, afterEach, it, expect, vi } from 'vitest'
import { OnboardingDialog } from './OnboardingDialog'
import { useShell } from '../../app/shell/shellStore'
import { qk } from '../../app/queryClient'
import { useLocaleStore } from '../../i18n'
vi.mock('../../services/systemApi',()=>({getOnboardingStatus:vi.fn().mockResolvedValue({completed_steps:[],counts:{}}),seedDemoWorkspace:vi.fn()}))
vi.mock('../../services/aiSettingsApi',()=>({getAllProviders:vi.fn().mockResolvedValue([])}))
vi.mock('./ConnectAIPanel',()=>({ConnectAIPanel:({onConnected}: {onConnected:()=>void})=><button onClick={onConnected}>finish connection</button>}))
let host:HTMLDivElement,root:Root,client:QueryClient
function Location(){return <output data-location>{useLocation().search}</output>}
beforeEach(()=>{
 useLocaleStore.getState().setLocale('zh-CN');useShell.getState().setOnboardingOpen(true)
 client=new QueryClient({defaultOptions:{queries:{retry:false}}})
 host=document.createElement('div');document.body.append(host);root=createRoot(host)
})
afterEach(()=>{act(()=>root.unmount());host.remove();client.clear();useShell.getState().setOnboardingOpen(false)})
it('starts with the learner goal and retains the connection screen through the provider refresh',async()=>{
 await act(async()=>root.render(<QueryClientProvider client={client}><MemoryRouter><OnboardingDialog/><Location/></MemoryRouter></QueryClientProvider>))
 expect(document.body.textContent).not.toContain('finish connection')
 const input=document.querySelector<HTMLInputElement>('#onboarding-goal')!
 await act(async()=>{input.value='Prepare for my index interview';Simulate.change(input)})
 const click=async(text:string)=>act(async()=>Array.from(document.querySelectorAll('button')).find(b=>b.textContent?.trim()===text)!.click())
 await click('从这个目标开始')
 await act(async()=>client.setQueryData(qk.providers,[{enabled:true,model:'test',api_key_masked:'configured'}]))
 expect(document.body.textContent).toContain('finish connection')
 await click('finish connection')
 expect(document.querySelector('[data-location]')?.textContent).toBe('?draft=Prepare%20for%20my%20index%20interview')
 expect(document.body.textContent).not.toContain('线性代数')
})
