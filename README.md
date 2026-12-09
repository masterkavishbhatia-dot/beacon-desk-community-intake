# BeaconDesk

BeaconDesk turns rough community incident reports into a structured handover that a person can review. It accepts text, photos, voice memos, and optional location-based weather context. Gemini extracts details, then a separate audit and deterministic checks surface evidence, gaps, privacy concerns, and unsafe suggestions.

BeaconDesk does not contact emergency services and does not provide medical advice. For immediate danger, contact your local emergency number.

## Run locally

1. Create a virtual environment and install `requirements.txt`.
2. Copy `.env.example` to `.env` and add `GEMINI_API_KEY` for live Gemini processing. The application can also run its clearly labeled practice mode without a key.
3. Start the server with `uvicorn app.main:app --reload`.
4. Open `http://127.0.0.1:8000`.

## Main features

- Text intake, photo upload, microphone recording, and audio-file upload.
- Optional GPS coordinates for current weather context.
- Gemini structured incident summary, snapshot, review lists, and draft handover.
- Evidence and safety review before export actions unlock.
- Human sign-off for incomplete or flagged reports.
- PII masking, image metadata stripping, accessible controls, and responsive layout.

## Deployment

The project is configured for Vercel's Python runtime. Add `GEMINI_API_KEY` as an encrypted production environment variable in Vercel. The secret is read server-side and must not be placed in the browser.

## API

- `GET /healthz` — runtime and Gemini configuration status
- `GET /api/presets` — fictional practice scenarios
- `POST /api/triage` — analyze a text, image, and/or audio incident report
- `POST /api/confirm-action` — record a human review of a report

Generated reports may be incomplete or incorrect. Confirm facts with the reporter and an appropriate human coordinator before sharing or acting on them.
