// frontend/vite.config.js
import fs from 'node:fs'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const HERE = path.dirname(fileURLToPath(import.meta.url))
// Local checkout of the fab2make-data repo (sibling of the app repo by default).
const DATA_REPO = path.resolve(HERE, process.env.FAB2MAKE_DATA_REPO || '../../data')
const PAPERS_DIR = path.join(DATA_REPO, 'papers')
const MIME = { '.pdf': 'application/pdf', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.json': 'application/json', '.txt': 'text/plain; charset=utf-8' }

// In `npm run dev`, serve the data repo's papers/ at /media/papers/ so images and
// PDFs work locally as on GitHub Pages (backend MEDIA_BASE_URL=http://localhost:5173/media).
function servePaperMedia() {
  return {
    name: 'serve-paper-media',
    configureServer(server) {
      server.middlewares.use('/media/papers', (req, res, next) => {
        const rel = decodeURIComponent((req.url || '').split('?')[0])
        const file = path.join(PAPERS_DIR, rel)
        if (!file.startsWith(PAPERS_DIR + path.sep) || !fs.existsSync(file) || !fs.statSync(file).isFile()) return next()
        res.setHeader('Content-Type', MIME[path.extname(file)] || 'application/octet-stream')
        fs.createReadStream(file).pipe(res)
      })
    },
  }
}

// https://vitejs.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, HERE, '')
  return {
    base: env.VITE_BASE_PATH || '/',
    plugins: [react(), tailwindcss(), servePaperMedia()],
  }
})
