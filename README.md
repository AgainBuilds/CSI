# Campus Correct

Campus Correct is a static student-facing site with a FastAPI backend. The **GitHub repository itself is the persistent data store** through GitHub's Contents API. No PostgreSQL, Firebase, or nested data folders are used.

## Repository layout — root files only

All application, data, and uploaded files live at the repository root:

- `index.html`, `styles.css`, `app.js` — GitHub Pages student site
- `admin.html`, `admin.js` — password-protected content manager
- `main.py`, `github_sync.py`, `requirements.txt` — Render API
- `courses.json`, `assignments.json`, `projects.json`, `questions.json`, `recommendations.json`, `contributors.json`, `uploads.json` — GitHub-backed collections
- uploaded files are committed as uniquely named root files such as `upload-<uuid>.pdf`

There are **no folders** in the intended project structure.

## Fixed academic scope

This instance is for **200 Level, First Semester**. The student interface has no level or semester selector. Course records do not need `level` or `semester` fields.

## Deploy the backend on Render

Create a new Render Web Service connected to `AgainBuilds/CSI`:

- Runtime: Python
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

Set environment variables:

- `GITHUB_TOKEN` — fine-grained GitHub token with **Contents: Read and write** for `AgainBuilds/CSI`
- `GITHUB_REPO` — `AgainBuilds/CSI`
- `GITHUB_BRANCH` — `main`
- `ADMIN_PASSWORD` — a long, unique admin password
- `CORS_ORIGINS` — your exact GitHub Pages origin (for example `https://againbuilds.github.io`); use `*` only temporarily while testing
- `MAX_UPLOAD_MB` — optional, defaults to 15

`render.yaml` is included as a deployment blueprint. Review the service name and environment settings before applying it.

## Connect the frontend

After Render deploys, replace `https://YOUR-RENDER-SERVICE.onrender.com` in both `app.js` and `admin.js` with the actual Render service URL. Commit the change.

Enable GitHub Pages for the repository, using the `main` branch and `/ (root)`. The root `index.html` is the student website. `admin.html` is the admin dashboard at `/admin.html`.

## Data and API

Public read endpoints:

- `GET /api/courses`
- `GET /api/assignments`
- `GET /api/projects`
- `GET /api/questions`
- `GET /api/recommendations`
- `GET /api/contributors`

Student question submission:

- `POST /api/questions` with `title`, `course`, `author`, and `body`

Admin endpoints require `Authorization: Bearer <ADMIN_PASSWORD>`:

- `POST /api/admin/login`
- `GET /api/admin/{collection}`
- `PUT /api/admin/{collection}` — replace a collection with a JSON array
- `POST /api/admin/{collection}` — add one item
- `PUT /api/admin/{collection}/{id}` — update one item
- `DELETE /api/admin/{collection}/{id}` — delete one item
- `POST /api/admin/upload` — upload a file to the repository root

The admin dashboard provides JSON collection editing and file upload. Upload responses include a raw GitHub URL; copy that URL into the relevant content record as `fileUrl`, `url`, or another field your frontend content uses.

## GitHub token permissions

The backend needs GitHub Contents read/write permission. The GitHub connector used in the previous attempt returned `403 Resource not accessible by integration`, so repository changes could not be pushed through that connection. Deploying the backend with your own Render environment token avoids putting that token in browser code.

## Important storage note

The backend fetches the latest file and its SHA before each write. GitHub rejects stale updates rather than silently overwriting a newer blob. A process lock prevents overlapping writes inside one running instance. If running multiple Render instances, keep one instance for this simple file-backed store to reduce simultaneous-write conflicts.

## Existing sample content

The original prototype's sample assignments and projects are included in the JSON seed files. The two sample courses matching the fixed 200 Level, First Semester scope are included. The prototype's out-of-scope 200 Level Second Semester and 300 Level courses are not exposed by this fixed-scope version. Replace sample content with verified department material through the admin dashboard.
