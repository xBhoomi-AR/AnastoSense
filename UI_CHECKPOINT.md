# AnastoSense frontend checkpoint

The archive includes the compiled React frontend. On Windows, from the extracted anastosense directory, create a Python environment with `py -m venv .venv`, install the supplied requirements with `.venv\Scripts\python -m pip install -r requirements.txt`, then run `start_anastosense.bat`. Open http://127.0.0.1:8000. The original single-file app is available at /legacy. Database writes affect your extracted demo copy.

For frontend development use Node 24 LTS and run `npm ci` and `npm run build` in frontend/. The production build bundles React Router, Tailwind, Lucide icons, ECharts, UI components and the supplied educational artwork. Node is unnecessary when serving the included build. Interface fonts fall back to local system fonts.

This intermediate release connects case selection, the overview, staged prediction, research topics, postoperative monitoring and simulator stepping to the existing API. Additional pages, detailed analytics, accessibility and final visual refinements are reserved for the next checkpoint.
