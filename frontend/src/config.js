// Build-time configuration (Vite env vars). Set in frontend/.env.local for local
// development, and as GitHub Actions variables for the Pages build.

// Django API (Google Cloud Run in production).
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

// Paper images and PDFs come with absolute URLs from the API (MEDIA_BASE_URL on
// the backend), served from the fab2make-data repo's GitHub Pages site.
