import { API_BASE_URL } from './config'

export type HealthResponse = { status: string; app: string }
export type User = { id: number; email: string; display_name: string; is_active: boolean }
export type AuthResponse = { user: User; message: string }

export type Settings = {
  theme: string
  rows: number
  output_name: string
  auto_open: boolean
  remember: boolean
  last_mode: string
  ai_url: string
  ai_model: string
}

export type Client = {
  id: number
  entity_type: string
  business_id: string
  nom: string
  categorie: string
  description: string
  date: string
  montant: number
  statut: string
  created_at: string
  updated_at: string
}

export type ClientCreate = {
  nom: string
  categorie?: string
  description?: string
  date: string
  montant?: number
  statut?: string
}

export type Product = {
  id: number
  entity_type: string
  business_id: string
  nom: string
  categorie: string
  description: string
  date: string
  montant: number
  statut: string
  created_at: string
  updated_at: string
}

export type ProductCreate = {
  nom: string
  categorie?: string
  description?: string
  date: string
  montant?: number
  statut?: string
}

export type Stock = {
  id: number
  entity_type: string
  business_id: string
  nom: string
  categorie: string
  description: string
  date: string
  montant: number
  statut: string
  created_at: string
  updated_at: string
}

export type StockCreate = {
  nom: string
  categorie?: string
  description?: string
  date: string
  montant?: number
  statut?: string
}

export type Invoice = {
  id: number
  entity_type: string
  business_id: string
  nom: string
  categorie: string
  description: string
  date: string
  montant: number
  statut: string
  created_at: string
  updated_at: string
}

export type InvoiceCreate = {
  nom: string
  categorie?: string
  description?: string
  date: string
  montant?: number
  statut?: string
}
export type DashboardCard = {
  key: string
  label: string
  value: string
  unit: string
  chip: string
  progress: number
}

export type DashboardStat = {
  total: number
  montant: number
  actifs: number
  inactifs: number
  en_attente: number
}

export type DashboardBreakdownRow = {
  type: string
  label: string
  count: number
  percentage: string
}

export type DashboardInvoice = {
  id: string
  name: string
  short_name: string
  amount: number
  short_amount: string
}

export type DashboardActivity = {
  id: number
  ts: string
  user: string
  action: string
  details: string
}

export type FeaturedTemplate = {
  id: string
  name: string
  category: string
  description: string
}

export type DashboardResponse = {
  stats: Record<string, DashboardStat>
  cards: DashboardCard[]
  total_records: number
  actifs_all: number
  total_amount: number
  total_amount_formatted: string
  breakdown: DashboardBreakdownRow[]
  chart: {
    invoices: DashboardInvoice[]
    max_amount: number
    nice_max: number
    total: number
    total_formatted: string
    extra_count: number
    footer: string
  }
  activity: DashboardActivity[]
  featured_templates: FeaturedTemplate[]
}

function getCookie(name: string): string | null {
  const m = document.cookie.match(new RegExp('(?:^|; )' + name.replace(/([.$?*|{}()\[\]\\/+^])/g, '\\$1') + '=([^;]*)'))
  return m ? decodeURIComponent(m[1]) : null
}

function prepareHeaders(init: RequestInit): Headers {
  const method = (init.method || 'GET').toUpperCase()
  const headers = new Headers(init.headers || {})
  if (!headers.has('Content-Type') && init.body) headers.set('Content-Type', 'application/json')
  // CSRF double-submit for state-changing requests (cookie set by backend on login/register)
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const csrf = getCookie('edp_csrf')
    if (csrf) headers.set('X-CSRF-Token', csrf)
  }
  return headers
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    credentials: 'include',
    ...init,
    headers: prepareHeaders(init),
  })
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (body && typeof body.detail === 'string') detail = body.detail
    } catch { /* ignore */ }
    throw new Error(detail)
  }
  const ct = res.headers.get('content-type') || ''
  if (ct.includes('application/json')) return (await res.json()) as T
  return (undefined as unknown) as T
}

async function requestBlob(path: string, init: RequestInit = {}): Promise<Blob> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    credentials: 'include',
    ...init,
    headers: prepareHeaders(init),
  })
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (body && typeof body.detail === 'string') detail = body.detail
    } catch { /* ignore */ }
    throw new Error(detail)
  }
  return await res.blob()
}

export async function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>('/health')
}

export async function getMe(): Promise<User> {
  return request<User>('/auth/me')
}

export async function login(email: string, password: string): Promise<AuthResponse> {
  return request<AuthResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
}

export async function register(email: string, password: string, display_name: string): Promise<AuthResponse> {
  return request<AuthResponse>('/auth/register', {
    method: 'POST',
    body: JSON.stringify({ email, password, display_name }),
  })
}

export async function logout(): Promise<void> {
  await request<{ message: string }>('/auth/logout', { method: 'POST' })
}

/* ═══════════════════════════════════════════════════════════════════════════════
   Settings (per-user, authenticated)
   ══════════════════════════════════════════════════════════════════════════════ */

export async function getSettings(): Promise<Settings> {
  return request<Settings>('/settings')
}

export async function updateSettings(payload: Partial<Settings>): Promise<Settings> {
  return request<Settings>('/settings', {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

/**
 * Browser-safe equivalent of the desktop "open automatically after generation".
 * A browser cannot silently launch Excel/PDF from a server response, so when
 * auto_open is enabled we start the download and let the user open the saved
 * file. Returns false when auto_open is disabled (or settings are unavailable).
 */
export async function autoOpenGeneratedFile(blob: Blob, filename: string): Promise<boolean> {
  try {
    const s = await getSettings()
    if (!s.auto_open) return false
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    return true
  } catch {
    return false
  }
}

export async function resetUserData(): Promise<{ message: string; deleted: number }> {
  return request<{ message: string; deleted: number }>('/settings/reset-data', {
    method: 'POST',
  })
}

export async function getDashboard(): Promise<DashboardResponse> {
  return request<DashboardResponse>('/dashboard')
}

export async function downloadAllExcel(): Promise<Blob> {
  return requestBlob('/exports/all.xlsx', { method: 'POST' })
}

export async function downloadAllPdf(): Promise<Blob> {
  return requestBlob('/exports/all.pdf', { method: 'POST' })
}

export async function generateTemplateExcel(templateId: string): Promise<Blob> {
  return requestBlob(`/exports/template/${encodeURIComponent(templateId)}.xlsx`, { method: 'POST' })
}

export async function getClients(): Promise<Client[]> {
  return request<Client[]>('/records/client')
}

export async function createClient(payload: ClientCreate): Promise<Client> {
  return request<Client>('/records/client', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function updateClient(id: number, payload: ClientCreate): Promise<Client> {
  return request<Client>(`/records/client/${id}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export async function deleteClient(id: number): Promise<void> {
  await request<{ message: string }>(`/records/client/${id}`, { method: 'DELETE' })
}

export async function downloadClientsExcel(ids?: string[]): Promise<Blob> {
  return requestBlob('/exports/records/client.xlsx', { method: 'POST', body: JSON.stringify(ids ? { ids } : {}) })
}

export async function downloadClientsPdf(ids?: string[]): Promise<Blob> {
  return requestBlob('/exports/records/client.pdf', { method: 'POST', body: JSON.stringify(ids ? { ids } : {}) })
}

export async function getProducts(): Promise<Product[]> {
  return request<Product[]>('/records/produit')
}

export async function createProduct(payload: ProductCreate): Promise<Product> {
  return request<Product>('/records/produit', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function updateProduct(id: number, payload: ProductCreate): Promise<Product> {
  return request<Product>(`/records/produit/${id}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export async function deleteProduct(id: number): Promise<void> {
  await request<{ message: string }>(`/records/produit/${id}`, { method: 'DELETE' })
}

export async function downloadProductsExcel(ids?: string[]): Promise<Blob> {
  return requestBlob('/exports/records/produit.xlsx', { method: 'POST', body: JSON.stringify(ids ? { ids } : {}) })
}

export async function downloadProductsPdf(ids?: string[]): Promise<Blob> {
  return requestBlob('/exports/records/produit.pdf', { method: 'POST', body: JSON.stringify(ids ? { ids } : {}) })
}

export async function getStock(): Promise<Stock[]> {
  return request<Stock[]>('/records/stock')
}

export async function createStock(payload: StockCreate): Promise<Stock> {
  return request<Stock>('/records/stock', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function updateStock(id: number, payload: StockCreate): Promise<Stock> {
  return request<Stock>(`/records/stock/${id}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export async function deleteStock(id: number): Promise<void> {
  await request<{ message: string }>(`/records/stock/${id}`, { method: 'DELETE' })
}

export async function downloadStockExcel(ids?: string[]): Promise<Blob> {
  return requestBlob('/exports/records/stock.xlsx', { method: 'POST', body: JSON.stringify(ids ? { ids } : {}) })
}

export async function downloadStockPdf(ids?: string[]): Promise<Blob> {
  return requestBlob('/exports/records/stock.pdf', { method: 'POST', body: JSON.stringify(ids ? { ids } : {}) })
}

export async function downloadBackupJson(): Promise<Blob> {
  return requestBlob('/exports/backup.json')
}

export async function getInvoices(): Promise<Invoice[]> {
  return request<Invoice[]>('/records/facture')
}

export async function createInvoice(payload: InvoiceCreate): Promise<Invoice> {
  return request<Invoice>('/records/facture', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function updateInvoice(id: number, payload: InvoiceCreate): Promise<Invoice> {
  return request<Invoice>(`/records/facture/${id}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export async function deleteInvoice(id: number): Promise<void> {
  await request<{ message: string }>(`/records/facture/${id}`, { method: 'DELETE' })
}

export async function downloadInvoicesExcel(ids?: string[]): Promise<Blob> {
  return requestBlob('/exports/records/facture.xlsx', { method: 'POST', body: JSON.stringify(ids ? { ids } : {}) })
}

export async function downloadInvoicesPdf(ids?: string[]): Promise<Blob> {
  return requestBlob('/exports/records/facture.pdf', { method: 'POST', body: JSON.stringify(ids ? { ids } : {}) })
}

export function generateRecordsWorkbook(entityType: 'client' | 'produit' | 'stock' | 'facture', ids?: string[]): Promise<Blob> {
  return requestBlob(`/generate/records/${encodeURIComponent(entityType)}.xlsx`, { method: 'POST', body: JSON.stringify(ids ? { ids } : {}) })
}

/* ═════════════════════════════════════════════════════════════════════════
   Générer (Excel Generator) types & API
   ════════════════════════════════════════════════════════════════════════ */

export type TemplateSummary = {
  id: string
  name: string
  category: string
  description: string
  title: string
  subtitle: string
  type: string
  type_label: string
  columns: string[]
  sample_rows: number
  source?: 'builtin' | 'custom'
}

export type TemplateDetail = {
  id: string
  name: string
  category: string
  description: string
  title: string
  subtitle: string
  columns: Array<{
    name: string
    width: number
    dtype: string
    total: boolean
    options: string[]
    hidden: boolean
    align: string
  }>
  sample_rows: any[][]
  display: Record<string, any>
  formatting: Record<string, any>
  planning: Record<string, any>
  type: string
  source: string
}

export type GenCategories = {
  categories: string[]
  types: Array<{ key: string; label: string }>
  themes: string[]
}

export type AiStatus = {
  connected: boolean
  message: string
  model: string
  url: string
}

export async function getTemplates(search?: string, category?: string): Promise<TemplateSummary[]> {
  const qs = new URLSearchParams()
  if (search) qs.set('search', search)
  if (category && category !== 'Tous') qs.set('category', category)
  const path = qs.toString() ? `/generate/templates?${qs.toString()}` : '/generate/templates'
  return request<TemplateSummary[]>(path)
}

export async function getTemplate(templateId: string): Promise<TemplateDetail> {
  return request<TemplateDetail>(`/generate/templates/${encodeURIComponent(templateId)}`)
}

export async function getGenCategories(): Promise<GenCategories> {
  return request<GenCategories>('/generate/categories')
}

export async function generateFromTemplate(templateId: string, filename?: string): Promise<Blob> {
  return requestBlob(`/generate/template/${encodeURIComponent(templateId)}`, {
    method: 'POST',
    body: JSON.stringify(filename ? { filename } : {}),
  })
}

export async function generateFromDescription(description: string, rows?: number, filename?: string): Promise<Blob> {
  return requestBlob('/generate/description', {
    method: 'POST',
    body: JSON.stringify({ description, rows, ...(filename ? { filename } : {}) }),
  })
}

export async function generateFromAi(description: string, rows?: number, filename?: string): Promise<Blob> {
  return requestBlob('/generate/ai', {
    method: 'POST',
    body: JSON.stringify({ description, rows, ...(filename ? { filename } : {}) }),
  })
}

export async function aiStatus(): Promise<AiStatus> {
  return request<AiStatus>('/generate/ai-status')
}

export async function generatePdf(templateId: string, filename?: string): Promise<Blob> {
  return requestBlob('/generate/pdf', {
    method: 'POST',
    body: JSON.stringify({ template_id: templateId, ...(filename ? { filename } : {}) }),
  })
}

/* ═════════════════════════════════════════════════════════════════════════
   Templates Studio (modèles personnalisés) types & API
   ════════════════════════════════════════════════════════════════════════ */

export type CustomTemplateSummary = {
  id: number
  template_id: string
  name: string
  definition: TemplateDetail
}

export async function getCustomTemplates(): Promise<CustomTemplateSummary[]> {
  return request<CustomTemplateSummary[]>('/templates/custom')
}

export async function createCustomTemplate(payload: {
  template_id: string
  name: string
  definition: TemplateDetail
}): Promise<CustomTemplateSummary> {
  return request<CustomTemplateSummary>('/templates/custom', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function updateCustomTemplate(
  templateId: string,
  payload: { name?: string; definition?: TemplateDetail }
): Promise<CustomTemplateSummary> {
  return request<CustomTemplateSummary>(`/templates/custom/${encodeURIComponent(templateId)}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export async function deleteCustomTemplate(templateId: string): Promise<void> {
  await request<{ message: string }>(`/templates/custom/${encodeURIComponent(templateId)}`, { method: 'DELETE' })
}

export async function generateFromCustomTemplate(templateId: string, filename?: string): Promise<Blob> {
  return requestBlob(`/generate/custom/${encodeURIComponent(templateId)}`, {
    method: 'POST',
    body: JSON.stringify(filename ? { filename } : {}),
  })
}

export async function generateCustomPdf(templateId: string, filename?: string): Promise<Blob> {
  return requestBlob('/generate/custom-pdf', {
    method: 'POST',
    body: JSON.stringify({ template_id: templateId, ...(filename ? { filename } : {}) }),
  })
}

/* ═════════════════════════════════════════════════════════════════════════
   Phase 12: Advanced features (preview, import/export, filename, versioning)
   ════════════════════════════════════════════════════════════════════════ */

export type TemplateVersion = {
  version_number: number
  name: string
  created_at: string | null
}

export async function generatePreview(templateId: string, filename?: string): Promise<Blob> {
  return requestBlob(`/generate/preview/${encodeURIComponent(templateId)}`, {
    method: 'POST',
    body: JSON.stringify(filename ? { filename } : {}),
  })
}

export async function exportCustomTemplateJson(templateId: string): Promise<Blob> {
  return requestBlob(`/templates/custom/${encodeURIComponent(templateId)}/export`)
}

export async function importCustomTemplateJson(file: File): Promise<{ id: number; template_id: string; name: string }> {
  const formData = new FormData()
  formData.append('file', file)
  const res = await fetch(`${API_BASE_URL}/templates/custom/import`, {
    credentials: 'include',
    headers: prepareHeaders({ method: 'POST' }),
    body: formData,
  })
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (body && typeof body.detail === 'string') detail = body.detail
    } catch { /* ignore */ }
    throw new Error(detail)
  }
  return res.json()
}

export async function getTemplateVersions(templateId: string): Promise<TemplateVersion[]> {
  return request<TemplateVersion[]>(`/templates/custom/${encodeURIComponent(templateId)}/versions`)
}

export async function restoreTemplateVersion(templateId: string, versionNumber: number): Promise<{ id: number; template_id: string; name: string }> {
  return request<{ id: number; template_id: string; name: string }>(
    `/templates/custom/${encodeURIComponent(templateId)}/versions/${versionNumber}/restore`,
    { method: 'POST' }
  )
}

/* ═════════════════════════════════════════════════════════════════════════════════
   Notifications (notifications API)
   ════════════════════════════════════════════════════════════════════════════════ */

export type Notification = {
  id: number
  title: string
  message: string
  type: string
  related_entity_type: string | null
  related_entity_id: string | null
  is_read: boolean
  created_at: string | null
}

export async function getNotifications(limit?: number): Promise<Notification[]> {
  const qs = limit ? `?limit=${limit}` : ''
  return request<Notification[]>(`/notifications${qs}`)
}

export async function getUnreadCount(): Promise<{ unread_count: number }> {
  return request<{ unread_count: number }>('/notifications/unread-count')
}

export async function markNotificationRead(notificationId: number): Promise<{ id: number; is_read: boolean }> {
  return request<{ id: number; is_read: boolean }>(`/notifications/${notificationId}/read`, { method: 'POST' })
}

export async function markAllNotificationsRead(): Promise<{ updated: number }> {
  return request<{ updated: number }>('/notifications/read-all', { method: 'POST' })
}

export async function deleteNotification(notificationId: number): Promise<void> {
  await request<{ message: string }>(`/notifications/${notificationId}`, { method: 'DELETE' })
}
