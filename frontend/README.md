# ScienceNet frontend

ScienceNet uses Next.js App Router, React, TypeScript, and Tailwind CSS.

## Development

Run these commands from the `frontend` directory:

```bash
npm install
npm run dev
```

The frontend expects the FastAPI backend at `http://127.0.0.1:8000` by default.
Set `NEXT_PUBLIC_API_URL` to override that base URL.

## Checks

```bash
npm run test
npm run lint
npm run test:e2e
npm run build
```
