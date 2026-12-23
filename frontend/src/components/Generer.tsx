import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import * as api from '../app/api'
import type { TemplateSummary, TemplateDetail, GenCategories, AiStatus, CustomTemplateSummary } from '../app/api'
import '../styles/index.css'

const ICONS: Record<string, string> = {
  generer: '\uE8AF',
  add: '\uE710',
  edit: '\uE70F',
  delete: '\uE74D',
  save: '\uE74E',
  reset: '\uE895',
  search: '\uE721',
  export: '\uE896',
  pdf: '\uE8A5',
  close: '\uE711',
  empty: '\uE8A5',
  warning: '\uE7BA',
  ai: '\uE7BA',
  download: '\uE896',
}

const GENERATION_MODES = [
  { key: 'template', label: 'Depuis un modèle', icon: ICONS.add },
  { key: 'description', label: 'Depuis une description', icon: ICONS.edit },
  { key: 'ai', label: 'IA / Ollama', icon: ICONS.ai },
]

const THEMES = [
  { key: 'professional', label: 'Professionnel' },
  { key: 'matrix', label: 'Matrix' },
  { key: 'warm', label: 'Chaleureux' },
]

const ROWS_OPTIONS = [10, 15, 20, 25, 30]

function Icon({ name, className, style }: { name: string; className?: string; style?: React.CSSProperties }) {
  return <span className={`icon ${className || ''}`.trim()} style={style} aria-hidden="true">{name}</span>
}

function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

type Notice = { kind: 'error' | 'success'; text: string }

function StatCard({
  icon, label, value, unit, accent, count,
}: {
  icon: string
  label: string
  value: string
  unit?: string
  accent: string
  count?: number
}) {
  return (
    <div className="dash-stat-card" style={{ ['--card-accent' as string]: accent }}>
      <div className="dash-stat-icon"><Icon name={icon} /></div>
      <div className="dash-stat-label">{label}</div>
      <div className="dash-stat-value">{value}{unit && <span className="dash-stat-unit">{unit}</span>}</div>
      {count !== undefined && <div className="dash-stat-chip">▲ {count} actif(s)</div>}
    </div>
  )
}

export default function Generer({ user }: { user: { id: number; display_name: string } }) {
  // Templates
  const [templates, setTemplates] = useState<TemplateSummary[]>([])
  const [templateLoading, setTemplateLoading] = useState(false)
  const [selectedTemplate, setSelectedTemplate] = useState<TemplateSummary | null>(null)
  const [templateDetail, setTemplateDetail] = useState<TemplateDetail | null>(null)
  const [categories, setCategories] = useState<GenCategories | null>(null)
  const [catFilter, setCatFilter] = useState('Tous')
  const [search, setSearch] = useState('')

  // Custom templates
  const [customTemplates, setCustomTemplates] = useState<CustomTemplateSummary[]>([])

  // Generation mode
  const [mode, setMode] = useState<('template' | 'description' | 'ai')>('template')

  // Description / AI input
  const [descInput, setDescInput] = useState('')
  const [rows, setRows] = useState(15)
  const [theme, setTheme] = useState('professional')
  const [outputName, setOutputName] = useState('design.xlsx')

  // AI status
  const [aiStatus, setAiStatus] = useState<AiStatus | null>(null)
  const [aiStatusLoading, setAiStatusLoading] = useState(false)

  // Generation state
  const [generating, setGenerating] = useState(false)
  const [genError, setGenError] = useState<string | null>(null)
  const [genSuccess, setGenSuccess] = useState<{ filename: string; blob: Blob } | null>(null)
  const [notice, setNotice] = useState<Notice | null>(null)

  const descRef = useRef<HTMLTextAreaElement | null>(null)

  // Load the user's persisted settings as generation defaults (theme, rows, output name).
  useEffect(() => {
    let active = true
    api.getSettings()
      .then((s) => {
        if (active) {
          setTheme(s.theme)
          setRows(s.rows)
          setOutputName(s.output_name)
        }
      })
      .catch(() => { /* non-fatal: keep local defaults */ })
    return () => { active = false }
  }, [])

  useEffect(() => {
    setTemplateLoading(true)
    api.getTemplates(search, catFilter === 'Tous' ? undefined : catFilter)
      .then((data) => { setTemplates(data); setTemplateLoading(false) })
      .catch((err) => { setTemplateLoading(false); setGenError(err instanceof Error ? err.message : 'Impossible de charger les modèles.') })

    api.getGenCategories()
      .then((data) => { setCategories(data) })
      .catch(() => { /* non-fatal */ })

    api.getCustomTemplates()
      .then((data) => { setCustomTemplates(data) })
      .catch(() => { /* non-fatal */ })
  }, [search, catFilter])

  useEffect(() => {
    setAiStatusLoading(true)
    api.aiStatus()
      .then((data) => { setAiStatus(data); setAiStatusLoading(false) })
      .catch(() => { setAiStatusLoading(false) })
  }, [])

  function clearNotice() { setNotice(null) }

  function showNotice(kind: Notice['kind'], text: string) {
    setNotice({ kind, text })
    window.setTimeout(clearNotice, 5000)
  }

  function selectTemplate(t: TemplateSummary & { source?: string }) {
    setSelectedTemplate(t)
    setMode('template')
    setOutputName(api_validFilename(t.name) || 'design.xlsx')
    setGenError(null)
    setGenSuccess(null)
    // Fetch detail for preview (built-in only; custom templates already have definition)
    if (t.source === 'custom') {
      setTemplateDetail(null)
      return
    }
    api.getTemplate(t.id)
      .then((detail) => { setTemplateDetail(detail) })
      .catch(() => { setTemplateDetail(null) })
  }

  function api_validFilename(name: string): string {
    const out = []
    for (const ch of String(name || '')) {
      if ('<>:"/\\|?*'.includes(ch)) out.push('_')
      else if (ch.charCodeAt(0) >= 32) out.push(ch)
    }
    let cleaned = out.join('').trim().replace(/\.$/g, '')
    if (!cleaned) cleaned = 'Mon_tableau'
    if (!cleaned.toLowerCase().endsWith('.xlsx')) cleaned += '.xlsx'
    return cleaned
  }

  async function handleGenerate() {
    setGenError(null)
    setGenSuccess(null)
    setGenerating(true)

    try {
      let blob: Blob
      let filename: string

      if (mode === 'template' && selectedTemplate) {
        if (selectedTemplate.source === 'custom') {
          blob = await api.generateFromCustomTemplate(selectedTemplate.id, outputName)
        } else {
          blob = await api.generateFromTemplate(selectedTemplate.id, outputName)
        }
        filename = outputName
        showNotice('success', `Classeur généré depuis « ${selectedTemplate.name} ».`)
      } else if (mode === 'description') {
        if (!descInput.trim()) {
          setGenError('Une description est requise.')
          setGenerating(false)
          return
        }
        blob = await api.generateFromDescription(descInput.trim(), rows, outputName)
        filename = outputName
        showNotice('success', 'Classeur généré depuis la description.')
      } else if (mode === 'ai') {
        if (!descInput.trim()) {
          setGenError('Une description est requise.')
          setGenerating(false)
          return
        }
        blob = await api.generateFromAi(descInput.trim(), rows, outputName)
        filename = outputName
        const usedAi = aiStatus?.connected
        showNotice('success', `Classeur généré ${usedAi ? 'via IA/Ollama' : 'via planificateur local (IA indisponible)'}.`)
      } else {
        setGenError('Mode de génération invalide.')
        setGenerating(false)
        return
      }

      setGenSuccess({ filename, blob })
      void api.autoOpenGeneratedFile(blob, filename).then((autoStarted) => {
        if (autoStarted) {
          showNotice('success', `Téléchargement automatique lancé : ${filename}. Ouvrez le fichier depuis vos téléchargements.`)
        }
      })
    } catch (err) {
      setGenError(err instanceof Error ? err.message : 'Génération échouée.')
    } finally {
      setGenerating(false)
    }
  }

  async function handleDownloadPdf() {
    if (!selectedTemplate) {
      setGenError('Sélectionnez un modèle pour exporter en PDF.')
      return
    }
    setGenerating(true)
    setGenError(null)
    try {
      let blob: Blob
      let filename: string
      const pdfName = outputName.replace('.xlsx', '.pdf')
      if (selectedTemplate.source === 'custom') {
        blob = await api.generateCustomPdf(selectedTemplate.id, pdfName)
      } else {
        blob = await api.generatePdf(selectedTemplate.id, pdfName)
      }
      filename = pdfName
      const autoStarted = await api.autoOpenGeneratedFile(blob, filename)
      if (!autoStarted) saveBlob(blob, filename)
      showNotice('success', autoStarted
        ? `PDF généré — téléchargement automatique lancé : ${filename}.`
        : 'PDF généré avec succès.')
    } catch (err) {
      setGenError(err instanceof Error ? err.message : 'Export PDF échoué.')
    } finally {
      setGenerating(false)
    }
  }

  function handleDownloadXlsx() {
    if (!genSuccess) {
      setGenError('Aucun classeur à télécharger. Générez d\'abord un classeur.')
      return
    }
    saveBlob(genSuccess.blob, genSuccess.filename)
    showNotice('success', `Téléchargement de ${genSuccess.filename} lancé.`)
  }

  const filteredTemplates = useMemo(() => {
    const q = search.trim().toLowerCase()
    const cat = catFilter === 'Tous' ? '' : catFilter
    const builtIn = templates.filter((t) => {
      if (cat && t.category !== cat) return false
      if (q) {
        const hay = `${t.name} ${t.description} ${t.category} ${t.title} ${t.type_label}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
    const custom = customTemplates.filter((t) => {
      if (q) {
        const hay = `${t.name} ${t.definition.description || ''} ${t.definition.category || ''}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
    return [
      ...builtIn.map((t) => ({ ...t, source: 'builtin' as const })),
      ...custom.map((t) => ({
        id: t.template_id,
        name: t.name,
        category: t.definition.category,
        description: t.definition.description,
        title: t.definition.title,
        subtitle: t.definition.subtitle,
        type: t.definition.type,
        type_label: t.definition.type,
        columns: t.definition.columns.map((c) => c.name),
        sample_rows: t.definition.sample_rows.length,
        source: 'custom' as const,
      })),
    ]
  }, [templates, customTemplates, search, catFilter])

  if (templateLoading && templates.length === 0) {
    return (
      <div className="dash-state">
        <span className="icon" style={{ fontSize: 26 }}>{ICONS.empty}</span>
        <strong>Chargement des modèles...</strong>
        <span>Lecture du catalogue de modèles intégré.</span>
      </div>
    )
  }

  const genTone = {
    template: { color: 'var(--accent)', bg: '#E8F0FE' },
    description: { color: 'var(--accent2)', bg: '#F0F9FF' },
    ai: { color: 'var(--warning)', bg: '#FFF7E6' },
  }

  return (
    <div className="generer-page">
      {notice && (
        <div className={notice.kind === 'error' ? 'form-error' : 'form-success'} style={{ marginBottom: 16 }} role="status">
          {notice.text}
        </div>
      )}

      <div className="card page-banner">
        <div className="banner-left">
          <div className="banner-icon"><Icon name={ICONS.generer} /></div>
          <div>
            <h2 className="banner-title">Générer</h2>
            <p className="banner-sub">Créez des classeurs Excel depuis des modèles, une description ou l'IA</p>
          </div>
        </div>
      </div>

      <div className="generer-grid">
        {/* Left: template gallery */}
        <div className="generer-left">
          <div className="generer-section">
            <div className="generer-section-head">
              <div className="generer-section-title">Catalogue de modèles</div>
            </div>
            <div className="generer-toolbar">
              <div className="filter-search">
                <Icon name={ICONS.search} />
                <input
                  className="input"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Rechercher un modèle…"
                  aria-label="Rechercher des modèles"
                />
              </div>
              <select
                className="input"
                value={catFilter}
                onChange={(e) => setCatFilter(e.target.value)}
                style={{ height: 40 }}
              >
                <option value="Tous">Toutes les catégories</option>
                {categories?.categories.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>

            <div className="template-grid">
              {filteredTemplates.length === 0 ? (
                <div className="template-empty">
                  <Icon name={ICONS.empty} style={{ fontSize: 24 }} />
                  <p>Aucun modèle trouvé</p>
                </div>
              ) : filteredTemplates.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  className={`template-card ${selectedTemplate?.id === t.id ? 'template-card-selected' : ''}`}
                  onClick={() => selectTemplate(t)}
                >
                  <div className="template-card-icon">{t.type_label.charAt(0)}</div>
                  <div className="template-card-info">
                    <div className="template-card-name">{t.name}</div>
                    <div className="template-card-cat">{t.category}</div>
                    <div className="template-card-desc">{t.description}</div>
                    <div className="template-card-meta">
                      <span className="template-chip">{t.type_label}</span>
                      {t.source === 'custom' && <span className="template-chip" style={{ background: 'rgba(156, 163, 175, 0.16)', color: '#6b7280' }}>Personnalisé</span>}
                      <span className="template-chip">{t.columns.length} col.</span>
                    </div>
                  </div>
                </button>
              ))}

            </div>
          </div>
          {templateDetail && selectedTemplate && (
            <div className="generer-section">
              <div className="generer-section-head">
                <div className="generer-section-title">Aperçu du modèle</div>
              </div>
              <div className="template-detail">
                <div className="template-detail-title">{templateDetail.title}</div>
                <div className="template-detail-sub">{templateDetail.subtitle}</div>
                <div className="template-detail-cols">
                  <span className="template-chip">{templateDetail.type}</span>
                  <span className="template-chip">{templateDetail.columns.length} colonnes</span>
                  <span className="template-chip">{templateDetail.sample_rows.length} lignes d'exemple</span>
                </div>
                <div className="template-detail-columns">
                  <strong>Colonnes:</strong> {templateDetail.columns.map((c) => c.name).join(', ')}
                </div>
                {templateDetail.columns.some((c) => c.options.length > 0) && (
                  <div className="template-detail-cols">
                    <strong>Listes déroulantes:</strong>
                    {templateDetail.columns.filter((c) => c.options.length > 0).map((c) => (
                      <span key={c.name} className="template-chip">{c.name}: {c.options.join(', ')}</span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Right: generation panel */}
        <div className="generer-right">
          <div className="generer-section">
            <div className="generer-section-head">
              <div className="generer-section-title">Génération</div>
            </div>

            {/* Mode selector */}
            <div className="mode-selector">
              {GENERATION_MODES.map((m) => {
                const tone = genTone[m.key as keyof typeof genTone]
                return (
                  <button
                    key={m.key}
                    type="button"
                    className={`mode-btn ${mode === m.key ? 'mode-btn-active' : ''}`}
                    style={{ color: tone.color, background: mode === m.key ? tone.bg : 'transparent' }}
                    onClick={() => {
                      setMode(m.key as any)
                      setGenError(null)
                      setGenSuccess(null)
                    }}
                  >
                    <Icon name={m.icon} style={{ fontSize: 14 }} />
                    <span>{m.label}</span>
                  </button>
                )
              })}
            </div>

            {/* Description input (for description and AI modes) */}
            {(mode === 'description' || mode === 'ai') && (
              <div className="generer-field">
                <label>Description *</label>
                <textarea
                  ref={descRef}
                  className="input"
                  value={descInput}
                  onChange={(e) => setDescInput(e.target.value)}
                  placeholder="Décrivez le classeur souhaité (ex: suivi de budget avec catégories et totaux)"
                  rows={4}
                  style={{ minHeight: 100 }}
                />
                <p className="field-hint">Exemples : "suivi de budget", "inventaire avec alertes", "facture avec quantité et prix unitaire"</p>
              </div>
            )}

            {/* AI status (for AI mode) */}
            {mode === 'ai' && (
              <div className="ai-status">
                <Icon name={ICONS.ai} style={{ fontSize: 14, marginRight: 6 }} />
                <span>
                  {aiStatusLoading ? 'Vérification de l\'IA…'
                    : aiStatus?.connected
                      ? `IA connectée : ${aiStatus.model} (${aiStatus.url})`
                      : `IA indisponible — planificateur local utilisé`}
                </span>
                {aiStatusLoading && <span className="ai-status-spinner">…</span>}
              </div>
            )}

            {/* Template mode: selected template info + PDF button */}
            {mode === 'template' && selectedTemplate && (
              <div className="template-selected">
                <span className="template-chip">Modèle: {selectedTemplate.name}</span>
                <span className="template-chip">{selectedTemplate.category}</span>
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={generating}
                  onClick={handleDownloadPdf}
                >
                  <Icon name={ICONS.pdf} style={{ fontSize: 14, marginRight: 6 }} />
                  Exporter PDF
                </button>
              </div>
            )}

            {/* Settings */}
            <div className="generer-settings">
              <div className="generer-field">
                <label>Thème</label>
                <select
                  className="input"
                  value={theme}
                  onChange={(e) => setTheme(e.target.value)}
                  style={{ height: 40 }}
                >
                  {THEMES.map((t) => (
                    <option key={t.key} value={t.key}>{t.label}</option>
                  ))}
                </select>
              </div>

              <div className="generer-field">
                <label>Lignes d'exemple</label>
                <select
                  className="input"
                  value={rows}
                  onChange={(e) => setRows(parseInt(e.target.value, 10))}
                  style={{ height: 40 }}
                >
                  {ROWS_OPTIONS.map((r) => (
                    <option key={r} value={r}>{r}</option>
                  ))}
                </select>
              </div>

              <div className="generer-field">
                <label>Nom du fichier</label>
                <input
                  className="input"
                  value={outputName}
                  onChange={(e) => setOutputName(e.target.value)}
                  placeholder="design.xlsx"
                />
              </div>
            </div>

            {/* Generate button */}
            <button
              type="button"
              className="btn btn-primary gen-btn"
              disabled={generating || (mode === 'template' && !selectedTemplate)}
              onClick={handleGenerate}
            >
              {generating ? (
                <>
                  <Icon name={ICONS.save} style={{ fontSize: 14, marginRight: 8 }} />
                  Génération…
                </>
              ) : (
                <>
                  <Icon name={ICONS.save} style={{ fontSize: 14, marginRight: 8 }} />
                  {mode === 'template' ? 'Générer le classeur' : 'Générer depuis la description'}
                </>
              )}
            </button>

            {genError && (
              <div className="form-error" role="alert" style={{ marginTop: 10 }}>
                {genError}
              </div>
            )}

            {/* Download */}
            {genSuccess && (
              <div className="gen-download">
                <span className="gen-download-icon">✓</span>
                <div>
                  <strong>Classeur généré</strong>
                  <div className="gen-download-name">{genSuccess.filename}</div>
                </div>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={handleDownloadXlsx}
                >
                  <Icon name={ICONS.download} style={{ fontSize: 14, marginRight: 6 }} />
                  Télécharger
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
