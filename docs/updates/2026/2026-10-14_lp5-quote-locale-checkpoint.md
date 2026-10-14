# 2026-10-14 | LP5 Focus/Today quotation language consistency

Code implementation complete in the development branch; not deployed.

- Both Today and Focus now render quotations with the same frontend MotivationQuoteContent UI. Existing English presets are translated to Chinese in the Chinese UI, and older Chinese presets translated in the English UI. User-provided and AI-generated quotation text is never modified or translated.
- The backend current-quote endpoint uses the X-Mnemox-Locale header when supplied, falling back to user persisted locale for non-browser clients. Existing mixed-language preset rows are filtered by selected locale, while custom/AI records remain eligible as originally written. An account that has only the wrong-language legacy presets receives an ephemeral localized preset without rewriting DB content or exposing another account's quote.
- Both components use the existing motivation/current API, same query key, and same React presentation component. Explicit custom quote selection continues to work across locales.
- New backend tests cover mixed legacy presets in zh/en, stale-language fallback, private user isolation, custom manual selected quote. New frontend tests cover translating both old preset languages and leaving custom/AI text alone.
- Verification: backend 22 tests passed including previous quote and English demo behavior; frontend all 75 test files / 486 tests passed. TS, ESLint, i18n, prod build passed.
- Step 7 browser test still needed for a user toggling locale while Focus and Today are open.
