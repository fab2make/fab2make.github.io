# Fab2Make frontend

React 19 + Vite + Tailwind. Deployed to GitHub Pages by `.github/workflows/deploy-pages.yml`.

```bash
npm ci
cp .env.example .env.local   # VITE_API_BASE_URL, VITE_BASE_PATH
npm run dev                  # http://localhost:5173 (also serves the data repo at /media)
npm run build                # dist/ (+ 404.html SPA fallback for GitHub Pages)
```
