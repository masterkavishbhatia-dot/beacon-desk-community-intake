# BeaconDesk

[![Quality checks](https://github.com/masterkavishbhatia-dot/beacon-desk-community-intake/actions/workflows/quality.yml/badge.svg)](https://github.com/masterkavishbhatia-dot/beacon-desk-community-intake/actions/workflows/quality.yml)

BeaconDesk turns rough community incident reports into a structured handover that a person can review. It accepts text, photos, voice memos, and optional location-based weather context. Gemini extracts details, then a separate audit and deterministic checks surface evidence, gaps, privacy concerns, and unsafe suggestions.

BeaconDesk does not contact emergency services and does not provide medical advice. For immediate danger, contact your local emergency number.

## Chosen vertical

**Emergency and disaster response:** community incident intake and responder handover. BeaconDesk helps a community member or coordinator turn fragmented incident notes into a clearer report for a human response team.

## Approach and decision logic

The app accepts rough text, a scene photo, and/or a voice memo. Gemini extracts a structured incident snapshot with evidence and uncertainty. A second Gemini pass audits the draft for unsupported details and contradictions. Deterministic checks then review key fields, public-alert PII, and hazard-specific safety notes. Missing or conflicting information lowers readiness and keeps sharing actions locked until a person reviews the report.

With no API key, the practice mode recognizes only its clearly labeled fictional scenarios. Unknown reports stay unclassified rather than receiving invented incident details.

## How the solution works

1. Enter a report, attach a photo or audio memo, and optionally add coordinates for weather context.
2. The server masks text identifiers and removes image metadata before processing.
3. Gemini creates the structured report and a separate audit.
4. The verification gate displays evidence, confidence, missing details, and follow-up questions.
5. A human reviews or signs off before the app enables handover exports.

BeaconDesk does not dispatch units, contact authorities, or make decisions on a responder's behalf.

## Assumptions

- The person using the app is gathering information for a human coordinator; they will confirm it with the reporter before sharing.
- Location and affected-person counts can be unknown. The app should preserve that uncertainty instead of guessing.
- Weather is optional context and does not verify an incident.
- Demo examples are fictional and must not be treated as real alerts.
- There is no external dispatch integration or persistent database; audit review records are held in the running app instance.

## Run locally

1. Create a virtual environment and install `requirements.txt`.
2. Copy `.env.example` to `.env` and add `GEMINI_API_KEY` for live Gemini processing. The application can also run its clearly labeled practice mode without a key.
3. Start the server with `uvicorn app.main:app --reload`.
4. Open `http://127.0.0.1:8000`.

## Run quality checks

Install the development dependencies and run the automated suite:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-fail-under=80
```

The suite checks PII masking, image metadata removal, accepted upload formats, request validation, security headers, safe provider-error handling, signed human review, and accessible/SEO markup. GitHub Actions runs it for every push to `main` and every pull request.

## Main features

- Text intake, photo upload, microphone recording, and audio-file upload.
- Optional GPS coordinates for current weather context.
- Gemini structured incident summary, snapshot, review lists, and draft handover.
- Evidence and safety review before export actions unlock.
- Human sign-off for incomplete or flagged reports.
- PII masking, image metadata stripping, accessible controls, and responsive layout.
- Search metadata, social preview card, structured WebApplication data, sitemap, and crawler rules.

## Deployment

The project is configured for Vercel's Python runtime. Add `GEMINI_API_KEY` as an encrypted production environment variable in Vercel. The secret is read server-side and must not be placed in the browser.

## API

- `GET /healthz` — runtime and Gemini configuration status
- `GET /api/presets` — fictional practice scenarios
- `POST /api/triage` — analyze a text, image, and/or audio incident report
- `POST /api/confirm-action` — record a human review of a report
- `GET /robots.txt` and `GET /sitemap.xml` — crawler guidance and public-page discovery

Generated reports may be incomplete or incorrect. Confirm facts with the reporter and an appropriate human coordinator before sharing or acting on them.
