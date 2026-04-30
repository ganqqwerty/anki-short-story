# Managed Backend

This workspace contains the hosted backend for Anki Short Story.

## Capabilities

- Browser login with Google OAuth and email magic links
- Device-link auth flow for the Anki desktop add-on
- Managed model catalog and LLM forwarding for OpenAI and Gemini
- Credit-aware billing/account pages backed by Schematic

## Environment

Copy `.env.example` to `.env.local` and fill in:

- `DATABASE_URL`
- `AUTH_SECRET`
- Google OAuth credentials
- SMTP credentials for magic-link email
- OpenAI and Gemini API keys
- Schematic secret key and component ids

## Commands

```bash
npm install
npm run dev
npm run test
npm run lint
npm run typecheck
npm run check
npm run build
npm run db:generate
npm run db:push
```

## Notes

- This app uses PostgreSQL via Drizzle.
- Schematic remains the billing system of record.
- The add-on should use the device-link and managed API routes rather than browser cookies.
- `npm run build` requires a valid `DATABASE_URL` in `.env.local`; the Next.js
  build evaluates code that touches database configuration.
