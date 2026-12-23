export const APP_NAME = 'ExcelDesignerPro'
export const APP_VERSION = 'v2.0'

// Same-origin by default: the reverse proxy serves the SPA and /api together.
// Override with VITE_API_BASE_URL only for split-origin deployments.
export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || '/api'
