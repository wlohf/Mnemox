// Audit literal user-actionable FastAPI errors so the English UI never falls
// back to an unhelpful generic status message for these common workflows.
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const dict = JSON.parse(fs.readFileSync(path.join(root, 'frontend/src/i18n/en-US.json'), 'utf8'))
const routes = ['auth', 'ai_settings', 'chat', 'materials', 'notes', 'plans', 'goals', 'wrong_questions']
const missing = new Set()
let checked = 0
for (const route of routes) {
  const code = fs.readFileSync(path.join(root, 'backend/app/routers', route + '.py'), 'utf8')
  // Only static quoted detail= values; f-string errors still require a stable
  // backend error code or a separate parameterized translation.
  for (const re of [/\bdetail\s*=\s*"((?:\\.|[^"\\])*)"/gs, /\bdetail\s*=\s*'((?:\\.|[^'\\])*)'/gs]) {
    for (const match of code.matchAll(re)) {
      const source = match[1]
      if (!/[\u3400-\u9fff]/.test(source)) continue
      checked++
      if (!dict[source]) missing.add(route + ': ' + source)
    }
  }
}
if (missing.size) {
  console.error('Missing translations for literal backend errors:')
  for (const line of [...missing].sort()) console.error(line)
  process.exitCode = 1
} else {
  console.log('Backend API error i18n audit ok: ' + checked + ' literals checked.')
}
