# Final Software-Only Release Status

All software-only integration items derived from `AnastoSense_Revised.zip` have been completed, built on Windows (`Node.js v26.15.0`, `npm 11.21.3`), and verified:

- Production React bundle freshly compiled into `frontend/dist` (`tsc --noEmit && vite build`, exit code `0`).
- Software-only demonstration labels applied across UI and docs (`README.md`, `demo/jury_script.md`, `demo/video_script.md`, `docs/presentation_content.md`, `docs/deployment.md`, `docs/validation_report.md`); `/plots` mounted cleanly in `backend/main.py`; `useResource` empty-path 404 resolved in `frontend/src/data.ts`; tablet (`768px`) and mobile (`360px`–`390px`) overflow/drawer polish verified.
- Full verification executed (`.\.venv\Scripts\pytest.exe -v`: `20 passed, 0 failed`), including Playwright Chromium E2E checks of the React SPA across `360px`–`1440px` and the preserved `/legacy` interface.
