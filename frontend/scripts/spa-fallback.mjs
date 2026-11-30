// GitHub Pages has no server-side routing: a deep link like /papers/123 would
// 404. Pages serves 404.html for unknown paths, so make it the app shell.
import { copyFileSync } from 'node:fs'
copyFileSync('dist/index.html', 'dist/404.html')
console.log('spa-fallback: dist/404.html written')
