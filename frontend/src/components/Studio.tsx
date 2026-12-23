import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import * as api from '../app/api'
import type { TemplateDetail, CustomTemplateSummary, TemplateVersion } from '../app/api'
import '../styles/index.css'

const ICONS: Record<string, string> = {
  template: '\uE8A5',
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
  download: '\uE896',
  plus: '\uE710',
  minus: '\uE711',
  preview: '\uE724',
  import: '\uE8C9',
  history: '\uE84D',
  restore: '\uE74E',
  file: '\uE8BB',
}

const TEMPLATE_TYPES: Array<{ key: string; label: string }> = [
  { key: 'TABLE', label: 'Tableau' },
  { key: 'PLANNING', label: 'Planning' },
  { key: 'REPORT', label: 'Rapport' },
  { key: 'FORM', label: 'Formulaire' },
  { key: 'DASHBOARD', label: 'Tableau de bord' },
  { key: 'CARD', label: 'Carte' },
  { key: 'DOCUMENT', label: 'Document' },
]

const DATA_TYPES: Array<{ key: string; label: string }> = [
  { key: 'text', label: 'Texte' },
  { key: 'number', label: 'Nombre' },
  { key: 'currency', label: 'Devise' },
  { key: 'date', label: 'Date' },
  { key: 'percent', label: 'Pourcentage' },
]

const TEMPLATE_CATEGORIES = [
  'Administration', 'Ventes', 'Produits', 'Stock', 'Finance', 'Planning',
  'Rapports', 'Communication', 'Événements', 'Ressources humaines',
  'Marketing', 'Éducation', 'Logistique', 'Immobilier', 'Services',
  'Personnel', 'Entreprise', 'Documents professionnels', 'Modèles de CV',
  'Cartes de visite', 'Projets', 'Autre',
]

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

function defaultColumn(index: number): TemplateDetail['columns'][0] {
  return {
    name: `Colonne ${index + 1}`,
    width: 16,
    dtype: 'text',
    total: false,
    options: [],
    hidden: false,
    align: '',
  }
}

function defaultDefinition(): TemplateDetail {
  return {
    id: 'tpl-custom',
    name: 'Nouveau modèle',
    category: 'Autre',
    description: '',
    title: 'Mon modèle',
    subtitle: '',
    columns: [defaultColumn(0), defaultColumn(1)],
    sample_rows: [],
    display: {
      show_title: true,
      show_subtitle: true,
      show_row_numbers: false,
      show_borders: true,
      enable_filters: true,
      auto_fit: true,
      include_sample_data: true,
    },
    formatting: {
      title_fill: '1F4E78',
      title_color: 'FFFFFF',
      header_fill: '1F4E78',
      header_color: 'FFFFFF',
      band_fill: 'D9E2F3',
      total_fill: 'FFF2CC',
      title_height: 30,
      header_height: 24,
      conditional: 'none',
      accent: '1F4E78',
      chart: { type: 'none' },
    },
    planning: {},
    type: 'TABLE',
    source: 'custom',
  }
}

export default function Studio({ user }: { user: { id: number; display_name: string } }) {
  // List state
  const [templates, setTemplates] = useState<CustomTemplateSummary[]>([])
  const [listLoading, setListLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [notice, setNotice] = useState<Notice | null>(null)

  // Editor state
  const [editorOpen, setEditorOpen] = useState(false)
  const [editing, setEditing] = useState<CustomTemplateSummary | null>(null)
  const [def, setDef] = useState<TemplateDetail>(defaultDefinition())
  const [formError, setFormError] = useState('')
  const [editorBusy, setEditorBusy] = useState(false)

  // Generation state
  const [generating, setGenerating] = useState(false)
  const [genSuccess, setGenSuccess] = useState<{ filename: string; blob: Blob } | null>(null)
  const [genError, setGenError] = useState<string | null>(null)

  // Preview state
  const [previewOpen, setPreviewOpen] = useState(false)
  const [previewHtml, setPreviewHtml] = useState<string | null>(null)
  const [previewTemplate, setPreviewTemplate] = useState<CustomTemplateSummary | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)

  // Import state
  const [importOpen, setImportOpen] = useState(false)
  const [importBusy, setImportBusy] = useState(false)

  // Version state
  const [versions, setVersions] = useState<TemplateVersion[]>([])
  const [versionsOpen, setVersionsOpen] = useState(false)
  const [versionsTemplate, setVersionsTemplate] = useState<CustomTemplateSummary | null>(null)
  const [versionsBusy, setVersionsBusy] = useState(false)

  const nameRef = useRef<HTMLInputElement | null>(null)
  const fileRef = useRef<HTMLInputElement | null>(null)

  useEffect(() => {
    loadTemplates()
  }, [])

  function loadTemplates() {
    setListLoading(true)
    api.getCustomTemplates()
      .then((data) => { setTemplates(data); setListLoading(false) })
      .catch((err) => { setListLoading(false); showNotice('error', err instanceof Error ? err.message : 'Impossible de charger les modèles.') })
  }

  function clearNotice() { setNotice(null) }

  function showNotice(kind: Notice['kind'], text: string) {
    setNotice({ kind, text })
    window.setTimeout(clearNotice, 5000)
  }

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return templates.filter((t) => {
      if (!q) return true
      const hay = `${t.name} ${t.definition.description || ''} ${t.definition.category || ''}`.toLowerCase()
      return hay.includes(q)
    })
  }, [templates, search])

  function openCreate() {
    setEditing(null)
    setDef(defaultDefinition())
    setFormError('')
    setEditorOpen(true)
  }

  function openEdit(t: CustomTemplateSummary) {
    setEditing(t)
    setDef(t.definition)
    setFormError('')
    setEditorOpen(true)
  }

  function closeEditor() {
    setEditorOpen(false)
    setEditing(null)
    setFormError('')
  }

  async function saveDefinition() {
    setFormError('')
    setEditorBusy(true)
    try {
      if (editing) {
        await api.updateCustomTemplate(editing.template_id, {
          name: def.name,
          definition: def,
        })
        showNotice('success', `Modèle « ${def.name} » mis à jour.`)
      } else {
        await api.createCustomTemplate({
          template_id: def.id,
          name: def.name,
          definition: def,
        })
        showNotice('success', `Modèle « ${def.name} » créé.`)
      }
      closeEditor()
      await loadTemplates()
    } catch (err) {
      setEditorBusy(false)
      setFormError(err instanceof Error ? err.message : 'Erreur lors de l\'enregistrement.')
    } finally {
      setEditorBusy(false)
    }
  }

  async function deleteTemplate(t: CustomTemplateSummary) {
    const confirmed = window.confirm(
      `Voulez-vous vraiment supprimer le modèle « ${t.name} » ?\nCette action est irréversible.`
    )
    if (!confirmed) return
    try {
      await api.deleteCustomTemplate(t.template_id)
      showNotice('success', `Modèle « ${t.name} » supprimé.`)
      await loadTemplates()
    } catch (err) {
      showNotice('error', err instanceof Error ? err.message : 'Suppression impossible.')
    }
  }

  async function generateFromCustom(t: CustomTemplateSummary, kind: 'excel' | 'pdf') {
    setGenError(null)
    setGenSuccess(null)
    setGenerating(true)
    try {
      let blob: Blob
      let filename: string
      if (kind === 'excel') {
        blob = await api.generateFromCustomTemplate(t.template_id)
        filename = `${t.name.replace(/[<>:"/\\|?*]/g, '_')}.xlsx`
        showNotice('success', `Classeur généré depuis « ${t.name} ».`)
      } else {
        blob = await api.generateCustomPdf(t.template_id)
        filename = `${t.name.replace(/[<>:"/\\|?*]/g, '_')}.pdf`
        showNotice('success', 'PDF généré avec succès.')
      }
      const autoStarted = await api.autoOpenGeneratedFile(blob, filename)
      if (autoStarted) {
        showNotice('success', `Fichier généré — téléchargement automatique lancé : ${filename}. Ouvrez le fichier depuis vos téléchargements.`)
      }
      setGenSuccess({ filename, blob })
    } catch (err) {
      setGenError(err instanceof Error ? err.message : 'Génération échouée.')
    } finally {
      setGenerating(false)
    }
  }

  function handleDownload() {
    if (!genSuccess) return
    saveBlob(genSuccess.blob, genSuccess.filename)
    showNotice('success', `Téléchargement de ${genSuccess.filename} lancé.`)
  }

  // Preview
  async function openPreview(t: CustomTemplateSummary) {
    setPreviewTemplate(t)
    setPreviewHtml(null)
    setPreviewLoading(true)
    setPreviewOpen(true)
    try {
      const blob = await api.generatePreview(t.template_id)
      const text = await blob.text()
      setPreviewHtml(text)
    } catch (err) {
      setGenError(err instanceof Error ? err.message : 'Aperçu impossible.')
    } finally {
      setPreviewLoading(false)
    }
  }

  function closePreview() {
    setPreviewOpen(false)
    setPreviewHtml(null)
    setPreviewTemplate(null)
  }

  // Import
  function openImport() {
    setImportOpen(true)
    if (fileRef.current) fileRef.current.value = ''
  }

  function closeImport() {
    setImportOpen(false)
  }

  async function handleImportFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    setImportBusy(true)
    try {
      const result = await api.importCustomTemplateJson(file)
      showNotice('success', `Modèle « ${result.name} » importé (ID ${result.template_id}).`)
      closeImport()
      await loadTemplates()
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Import impossible.')
    } finally {
      setImportBusy(false)
    }
  }

  // Export JSON
  async function exportTemplateJson(t: CustomTemplateSummary) {
    try {
      const blob = await api.exportCustomTemplateJson(t.template_id)
      saveBlob(blob, `${t.name.replace(/[<>:"/\\|?*]/g, '_')}.json`)
      showNotice('success', `Modèle « ${t.name} » exporté en JSON.`)
    } catch (err) {
      setGenError(err instanceof Error ? err.message : 'Export JSON impossible.')
    }
  }

  // Versions
  async function openVersions(t: CustomTemplateSummary) {
    setVersionsTemplate(t)
    setVersions([])
    setVersionsOpen(true)
    setVersionsBusy(true)
    try {
      const vs = await api.getTemplateVersions(t.template_id)
      setVersions(vs)
    } catch (err) {
      setGenError(err instanceof Error ? err.message : 'Impossible de charger les versions.')
    } finally {
      setVersionsBusy(false)
    }
  }

  function closeVersions() {
    setVersionsOpen(false)
    setVersionsTemplate(null)
  }

  async function restoreVersion(v: TemplateVersion) {
    if (!versionsTemplate) return
    setVersionsBusy(true)
    try {
      await api.restoreTemplateVersion(versionsTemplate.template_id, v.version_number)
      showNotice('success', `Version ${v.version_number} restaurée.`)
      closeVersions()
      await loadTemplates()
    } catch (err) {
      setGenError(err instanceof Error ? err.message : 'Restauration impossible.')
    } finally {
      setVersionsBusy(false)
    }
  }

  // Column editor helpers
  function addColumn() {
    setDef({ ...def, columns: [...(def.columns || []), defaultColumn(def.columns.length)] })
  }

  function removeColumn(index: number) {
    const next = [...(def.columns || [])]
    next.splice(index, 1)
    setDef({ ...def, columns: next })
  }

  function updateColumn(index: number, patch: Partial<TemplateDetail['columns'][0]>) {
    const next = [...(def.columns || [])]
    next[index] = { ...next[index], ...patch }
    setDef({ ...def, columns: next })
  }

  if (listLoading && templates.length === 0) {
    return (
      <div className="dash-state">
        <span className="icon" style={{ fontSize: 26 }}>{ICONS.empty}</span>
        <strong>Chargement des modèles...</strong>
      </div>
    )
  }

  return (
    <div className="studio-page">
      {notice && (
        <div className={notice.kind === 'error' ? 'form-error' : 'form-success'} style={{ marginBottom: 16 }} role="status">
          {notice.text}
        </div>
      )}

      <div className="card page-banner">
        <div className="banner-left">
          <div className="banner-icon"><Icon name={ICONS.template} /></div>
          <div>
            <h2 className="banner-title">Templates Studio</h2>
            <p className="banner-sub">Créez, éditez, prévisualisez et générez vos propres modèles Excel</p>
          </div>
        </div>
      </div>

      <div className="studio-grid">
        {/* Left: template list */}
        <div className="studio-left">
          <div className="studio-section">
            <div className="studio-section-head">
              <div className="studio-section-title">Mes modèles personnalisés</div>
            </div>
            <div className="studio-toolbar">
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
              <button
                type="button"
                className="btn btn-primary"
                onClick={openCreate}
              >
                <Icon name={ICONS.plus} style={{ fontSize: 14, marginRight: 6 }} />
                Nouveau modèle
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={openImport}
              >
                <Icon name={ICONS.import} style={{ fontSize: 14, marginRight: 6 }} />
                Importer JSON
              </button>
            </div>

            <div className="template-list">
              {filtered.length === 0 ? (
                <div className="template-empty">
                  <Icon name={ICONS.empty} style={{ fontSize: 24 }} />
                  <p>Aucun modèle personnalisé</p>
                  <p className="empty-desc">Cliquez sur "Nouveau modèle" pour en créer un.</p>
                </div>
              ) : filtered.map((t) => (
                <div key={t.template_id} className="template-list-card">
                  <div className="template-list-info">
                    <div className="template-list-name">{t.name}</div>
                    <div className="template-list-meta">
                      <span className="template-chip">{t.definition.type}</span>
                      <span className="template-chip">{t.definition.category}</span>
                      <span className="template-chip">{t.definition.columns.length} col.</span>
                    </div>
                    <p className="template-list-desc">{t.definition.description || '—'}</p>
                  </div>
                  <div className="template-list-actions">
                    <button
                      type="button"
                      className="icon-btn"
                      aria-label="Éditer"
                      onClick={() => openEdit(t)}
                    >
                      <Icon name={ICONS.edit} style={{ fontSize: 14, color: 'var(--accent2)' }} />
                    </button>
                    <button
                      type="button"
                      className="icon-btn"
                      aria-label="Prévisualiser"
                      onClick={() => openPreview(t)}
                    >
                      <Icon name={ICONS.preview} style={{ fontSize: 14, color: 'var(--accent)' }} />
                    </button>
                    <button
                      type="button"
                      className="icon-btn"
                      aria-label="Versions"
                      onClick={() => openVersions(t)}
                    >
                      <Icon name={ICONS.history} style={{ fontSize: 14, color: 'var(--txt-sec)' }} />
                    </button>
                    <button
                      type="button"
                      className="icon-btn"
                      aria-label="Exporter JSON"
                      onClick={() => exportTemplateJson(t)}
                    >
                      <Icon name={ICONS.file} style={{ fontSize: 14, color: '#6c757d' }} />
                    </button>
                    <button
                      type="button"
                      className="icon-btn"
                      aria-label="Générer Excel"
                      onClick={() => generateFromCustom(t, 'excel')}
                    >
                      <Icon name={ICONS.export} style={{ fontSize: 14, color: 'var(--accent)' }} />
                    </button>
                    <button
                      type="button"
                      className="icon-btn"
                      aria-label="Générer PDF"
                      onClick={() => generateFromCustom(t, 'pdf')}
                    >
                      <Icon name={ICONS.pdf} style={{ fontSize: 14, color: '#6c757d' }} />
                    </button>
                    <button
                      type="button"
                      className="icon-btn"
                      aria-label="Supprimer"
                      onClick={() => deleteTemplate(t)}
                      style={{ color: 'var(--error)' }}
                    >
                      <Icon name={ICONS.delete} style={{ fontSize: 14 }} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Right: editor */}
        <div className="studio-right">
          {editorOpen && (
            <div className="studio-editor">
              <div className="studio-editor-header">
                <div className="studio-editor-title">
                  {editing ? 'Modifier le modèle' : 'Nouveau modèle'}
                </div>
                <button type="button" className="icon-btn" onClick={closeEditor} aria-label="Fermer">
                  <Icon name={ICONS.close} style={{ fontSize: 14 }} />
                </button>
              </div>

              <form onSubmit={(e) => { e.preventDefault(); saveDefinition() }}>
                <div className="editor-field">
                  <label>ID du modèle *</label>
                  <input
                    className="input"
                    value={def.id}
                    onChange={(e) => setDef({ ...def, id: e.target.value.trim() || 'tpl' })}
                    placeholder="mon-modele"
                  />
                  <p className="field-hint">Identifiant unique utilisé pour générer ce modèle.</p>
                </div>

                <div className="editor-field">
                  <label>Nom *</label>
                  <input
                    ref={nameRef}
                    className="input"
                    value={def.name}
                    onChange={(e) => setDef({ ...def, name: e.target.value.trim() || 'Nouveau modèle' })}
                    autoFocus
                  />
                </div>

                <div className="editor-field-row">
                  <div className="editor-field">
                    <label>Catégorie</label>
                    <select
                      className="input"
                      value={def.category}
                      onChange={(e) => setDef({ ...def, category: e.target.value || 'Autre' })}
                      style={{ height: 40 }}
                    >
                      {TEMPLATE_CATEGORIES.map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                  </div>
                  <div className="editor-field">
                    <label>Type</label>
                    <select
                      className="input"
                      value={def.type}
                      onChange={(e) => setDef({ ...def, type: e.target.value })}
                      style={{ height: 40 }}
                    >
                      {TEMPLATE_TYPES.map((t) => (
                        <option key={t.key} value={t.key}>{t.label}</option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="editor-field">
                  <label>Titre</label>
                  <input
                    className="input"
                    value={def.title}
                    onChange={(e) => setDef({ ...def, title: e.target.value }) }
                  />
                </div>

                <div className="editor-field">
                  <label>Sous-titre</label>
                  <input
                    className="input"
                    value={def.subtitle}
                    onChange={(e) => setDef({ ...def, subtitle: e.target.value }) }
                  />
                </div>

                <div className="editor-field">
                  <label>Description</label>
                  <textarea
                    className="input"
                    value={def.description}
                    onChange={(e) => setDef({ ...def, description: e.target.value }) }
                    rows={3}
                    style={{ height: 80, resize: 'vertical' }}
                  />
                </div>

                {/* Columns editor */}
                <div className="editor-section">
                  <div className="editor-section-head">
                    <span>Colonnes</span>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={addColumn}
                    >
                      <Icon name={ICONS.plus} style={{ fontSize: 12, marginRight: 4 }} />
                      Ajouter
                    </button>
                  </div>
                  <div className="columns-list">
                    {def.columns.map((col, idx) => (
                      <div key={idx} className="column-row">
                        <div className="column-fields">
                          <div className="column-field">
                            <label style={{ fontSize: 11, fontWeight: 600, color: 'var(--txt-sec)' }}>Nom</label>
                            <input
                              className="input input-sm"
                              value={col.name}
                              onChange={(e) => updateColumn(idx, { name: e.target.value || 'Colonne' })}
                            />
                          </div>
                          <div className="column-field">
                            <label style={{ fontSize: 11, fontWeight: 600, color: 'var(--txt-sec)' }}>Type</label>
                            <select
                              className="input input-sm"
                              value={col.dtype}
                              onChange={(e) => updateColumn(idx, { dtype: e.target.value })}
                              style={{ height: 32 }}
                            >
                              {DATA_TYPES.map((dt) => (
                                <option key={dt.key} value={dt.key}>{dt.label}</option>
                              ))}
                            </select>
                          </div>
                          <div className="column-field">
                            <label style={{ fontSize: 11, fontWeight: 600, color: 'var(--txt-sec)' }}>Largeur</label>
                            <input
                              className="input input-sm"
                              type="number"
                              value={col.width}
                              onChange={(e) => updateColumn(idx, { width: Math.max(6, Math.min(60, parseInt(e.target.value) || 16)) })}
                              style={{ height: 32, width: 70 }}
                            />
                          </div>
                          <div className="column-field">
                            <label style={{ fontSize: 11, fontWeight: 600, color: 'var(--txt-sec)' }}>Total</label>
                            <select
                              className="input input-sm"
                              value={col.total ? 'true' : 'false'}
                              onChange={(e) => updateColumn(idx, { total: e.target.value === 'true' })}
                              style={{ height: 32 }}
                            >
                              <option value="false">Non</option>
                              <option value="true">Oui</option>
                            </select>
                          </div>
                          <div className="column-field">
                            <label style={{ fontSize: 11, fontWeight: 600, color: 'var(--txt-sec)' }}>Align.</label>
                            <select
                              className="input input-sm"
                              value={col.align}
                              onChange={(e) => updateColumn(idx, { align: e.target.value })}
                              style={{ height: 32 }}
                            >
                              <option value="">Défaut</option>
                              <option value="left">Gauche</option>
                              <option value="center">Centre</option>
                              <option value="right">Droite</option>
                            </select>
                          </div>
                          <div className="column-field column-actions">
                            <button
                              type="button"
                              className="icon-btn"
                              aria-label="Supprimer la colonne"
                              onClick={() => removeColumn(idx)}
                              style={{ color: 'var(--error)' }}
                            >
                              <Icon name={ICONS.minus} style={{ fontSize: 12 }} />
                            </button>
                          </div>
                        </div>
                        {col.options.length > 0 && (
                          <div className="column-options">
                            <span className="option-label">Liste déroulante:</span>
                            {col.options.join(', ')}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>

                <div className="editor-actions">
                  {formError && (
                    <div className="form-error" role="alert" style={{ marginBottom: 10 }}>
                      {formError}
                    </div>
                  )}
                  <button
                    type="button"
                    className="btn btn-secondary"
                    disabled={editorBusy}
                    onClick={closeEditor}
                  >
                    Annuler
                  </button>
                  <button
                    type="submit"
                    className="btn btn-primary"
                    disabled={editorBusy}
                  >
                    {editorBusy ? 'Enregistrement...' : 'Enregistrer le modèle'}
                  </button>
                </div>
              </form>
            </div>
          )}

          {/* Generation download */}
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
                onClick={handleDownload}
              >
                <Icon name={ICONS.download} style={{ fontSize: 14, marginRight: 6 }} />
                Télécharger
              </button>
            </div>
          )}
          {genError && (
            <div className="form-error" role="alert" style={{ marginTop: 10 }}>
              {genError}
            </div>
          )}
        </div>
      </div>

      {/* Preview modal */}
      {previewOpen && (
        <div className="modal-overlay" onClick={closePreview}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title">
                {previewTemplate ? `Aperçu — ${previewTemplate.name}` : 'Aperçu'}
              </div>
              <button type="button" className="icon-btn" onClick={closePreview} aria-label="Fermer">
                <Icon name={ICONS.close} style={{ fontSize: 14 }} />
              </button>
            </div>
            <div className="modal-body preview-modal-body">
              {previewLoading ? (
                <div className="dash-state" style={{ textAlign: 'center', padding: '40px 0' }}>
                  <span className="icon" style={{ fontSize: 26 }}>{ICONS.empty}</span>
                  <strong>Génération de l'aperçu...</strong>
                </div>
                ) : previewHtml ? (
                <div
                  className="preview-html"
                  // The preview HTML is generated server-side with all user-controlled
                  // values HTML-escaped (html_escape in generate.py). dangerouslySetInnerHTML
                  // is used only because the content is trusted server-escaped HTML.
                  dangerouslySetInnerHTML={{ __html: previewHtml }}
                />
              ) : null}
            </div>
            <div className="modal-footer">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={closePreview}
              >
                Fermer
              </button>
              {previewTemplate && !previewLoading && (
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => {
                    closePreview()
                    generateFromCustom(previewTemplate, 'excel')
                  }}
                >
                  <Icon name={ICONS.export} style={{ fontSize: 14, marginRight: 6 }} />
                  Générer Excel
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Import modal */}
      {importOpen && (
        <div className="modal-overlay" onClick={closeImport}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title">Importer un modèle JSON</div>
              <button type="button" className="icon-btn" onClick={closeImport} aria-label="Fermer">
                <Icon name={ICONS.close} style={{ fontSize: 14 }} />
              </button>
            </div>
            <div className="modal-body">
              <p style={{ fontSize: 12, color: 'var(--txt-mut)', margin: '0 0 14px' }}>
                Sélectionnez un fichier JSON exporté depuis ExcelDesignerPro. Le modèle sera importé sous un identifiant unique.
              </p>
              <div className="editor-field">
                <label>Fichier JSON *</label>
                <input
                  ref={fileRef}
                  type="file"
                  accept=".json"
                  onChange={handleImportFile}
                />
                {importBusy && <span style={{ fontSize: 11, color: 'var(--txt-mut)' }}>Importation en cours...</span>}
              </div>
              {formError && (
                <div className="form-error" role="alert" style={{ marginTop: 10 }}>
                  {formError}
                </div>
              )}
            </div>
            <div className="modal-footer">
              <button
                type="button"
                className="btn btn-secondary"
                disabled={importBusy}
                onClick={closeImport}
              >
                Annuler
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Versions modal */}
      {versionsOpen && (
        <div className="modal-overlay" onClick={closeVersions}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title">
                {versionsTemplate ? `Versions — ${versionsTemplate.name}` : 'Versions'}
              </div>
              <button type="button" className="icon-btn" onClick={closeVersions} aria-label="Fermer">
                <Icon name={ICONS.close} style={{ fontSize: 14 }} />
              </button>
            </div>
            <div className="modal-body">
              {versionsBusy ? (
                <div className="dash-state" style={{ textAlign: 'center', padding: '40px 0' }}>
                  <span className="icon" style={{ fontSize: 26 }}>{ICONS.empty}</span>
                  <strong>Chargement des versions...</strong>
                </div>
              ) : versions.length === 0 ? (
                <div className="template-empty" style={{ textAlign: 'center', padding: '20px 0' }}>
                  <Icon name={ICONS.empty} style={{ fontSize: 24 }} />
                  <p>Aucune version enregistrée</p>
                  <p className="empty-desc">Les versions sont créées automatiquement à chaque modification.</p>
                </div>
              ) : (
                <div className="versions-list">
                  {versions.map((v) => (
                    <div key={v.version_number} className="version-row">
                      <div className="version-info">
                        <span className="version-number">Version {v.version_number}</span>
                        <span className="version-name">{v.name}</span>
                        {v.created_at && (
                          <span className="version-date">{new Date(v.created_at).toLocaleString('fr-FR')}</span>
                        )}
                      </div>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => restoreVersion(v)}
                        disabled={versionsBusy}
                      >
                        <Icon name={ICONS.restore} style={{ fontSize: 12, marginRight: 4 }} />
                        Restaurer
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div className="modal-footer">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={closeVersions}
              >
                Fermer
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
