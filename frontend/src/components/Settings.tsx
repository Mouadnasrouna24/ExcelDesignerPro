import { useCallback, useEffect, useRef, useState } from 'react'
import * as api from '../app/api'
import type { Settings } from '../app/api'
import '../styles/index.css'

const ICONS: Record<string, string> = {
  settings: '\uE713',
  save: '\uE74E',
  reset: '\uE895',
  warning: '\uE7BA',
  info: '\uE946',
  download: '\uE896',
  folder: '\uE8B7',
  close: '\uE711',
}

const THEMES: Array<{ key: string; label: string }> = [
  { key: 'professional', label: 'Professionnel' },
  { key: 'matrix', label: 'Matrix' },
  { key: 'warm', label: 'Chaleureux' },
]

function applyTheme(theme: string) {
  document.documentElement.dataset.theme = theme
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

export default function Settings({ onSaved }: { onSaved?: (settings: Settings) => void }) {
  const [settings, setSettings] = useState<Settings | null>(null)
  const [local, setLocal] = useState<Settings | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState<Notice | null>(null)
  const [confirmReset, setConfirmReset] = useState(false)
  const [aboutOpen, setAboutOpen] = useState(false)
  const [testingAi, setTestingAi] = useState(false)
  const noticeRef = useRef<HTMLDivElement | null>(null)

  const clearNotice = useCallback(() => setNotice(null), [])

  function showNotice(kind: Notice['kind'], text: string) {
    setNotice({ kind, text })
    clearNotice()
    window.setTimeout(clearNotice, 5000)
  }

  useEffect(() => {
    function onDoc(e: MouseEvent) {
      if (noticeRef.current && !noticeRef.current.contains(e.target as Node)) setNotice(null)
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') { setAboutOpen(false); setConfirmReset(false) }
    }
    document.addEventListener('mousedown', onDoc)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDoc)
      document.removeEventListener('keydown', onKey)
    }
  }, [])

  useEffect(() => {
    if (settings) applyTheme(settings.theme)
  }, [settings?.theme])

  useEffect(() => {
    let active = true
    ;(async () => {
      try {
        const data = await api.getSettings()
        if (active) {
          setSettings(data)
          setLocal({ ...data })
          applyTheme(data.theme)
        }
      } catch (err) {
        if (active) showNotice('error', err instanceof Error ? err.message : 'Impossible de charger les paramètres.')
      } finally {
        if (active) setLoading(false)
      }
    })()
    return () => { active = false }
  }, [])

  function field<K extends keyof Settings>(key: K, value: Settings[K]) {
    setLocal((prev) => (prev ? { ...prev, [key]: value } : null))
  }

  async function handleSave() {
    if (!local) return
    const url = local.ai_url.trim()
    let validUrl = false
    try {
      const parsed = new URL(url)
      validUrl = (parsed.protocol === 'http:' || parsed.protocol === 'https:') && Boolean(parsed.host)
    } catch { /* invalid URL */ }
    if (!validUrl) {
      showNotice('error', "L'URL IA doit etre une URL http(s) valide.")
      return
    }
    if (!local.ai_model.trim()) {
      showNotice('error', 'Le modele IA est requis.')
      return
    }
    setSaving(true)
    setNotice(null)
    try {
      const updated = await api.updateSettings(local)
      setSettings(updated)
      setLocal({ ...updated })
      applyTheme(updated.theme)
      onSaved?.(updated)
      showNotice('success', 'Paramètres enregistrés.')
    } catch (err) {
      showNotice('error', err instanceof Error ? err.message : 'Enregistrement échoué.')
    } finally {
      setSaving(false)
    }
  }

  async function handleTestAi() {
    setTestingAi(true)
    setNotice(null)
    try {
      const status = await api.aiStatus()
      showNotice(
        status.connected ? 'success' : 'error',
        `${status.url} / ${status.model} — ${status.message}`,
      )
    } catch (err) {
      showNotice('error', err instanceof Error ? err.message : 'Test IA impossible.')
    } finally {
      setTestingAi(false)
    }
  }

  function handleResetConfirm() {
    setConfirmReset(true)
  }

  async function handleReset() {
    setConfirmReset(false)
    setNotice(null)
    try {
      await api.resetUserData()
      showNotice('success', 'Toutes vos données ont été réinitialisées. Vos paramètres sont conservés.')
    } catch (err) {
      showNotice('error', err instanceof Error ? err.message : 'Réinitialisation échouée.')
    }
  }

  async function handleBackup() {
    setNotice(null)
    try {
      const blob = await api.downloadBackupJson()
      saveBlob(blob, `edp_backup_${new Date().toISOString().slice(0, 10)}.json`)
      showNotice('success', 'Sauvegarde JSON téléchargée.')
    } catch (err) {
      showNotice('error', err instanceof Error ? err.message : 'Sauvegarde échouée.')
    }
  }

  if (loading) {
    return (
      <div className="card" style={{ maxWidth: 520, margin: '40px auto', padding: 32, textAlign: 'center' }}>
        <span className="icon" style={{ fontSize: 24 }}>{ICONS.settings}</span>
        <p className="muted" style={{ marginTop: 10 }}>Chargement des paramètres…</p>
      </div>
    )
  }
  if (!settings || !local) return null

  return (
    <div className="settings-page" style={{ display: 'flex', flexDirection: 'column', gap: 16, maxWidth: 900, margin: '0 auto' }}>
      {notice && (
        <div
          className={notice.kind === 'error' ? 'form-error' : 'form-success'}
          role="status"
          ref={noticeRef}
        >
          {notice.text}
        </div>
      )}

      <div className="card page-banner" style={{ padding: 20, marginBottom: 0 }}>
        <div className="banner-left" style={{ gap: 12 }}>
          <div className="banner-icon" style={{ background: 'rgba(37,99,235,0.18)', color: '#5B93FF', borderColor: 'rgba(59,130,246,0.18)' }}>
            <Icon name={ICONS.settings} />
          </div>
          <div>
            <h2 className="banner-title" style={{ fontSize: 20, margin: 0 }}>Paramètres</h2>
            <p className="banner-sub" style={{ margin: '4px 0 0', fontSize: 12 }}>Configuration de l'application</p>
          </div>
        </div>
      </div>

      {/* ── Preferences card ── */}
      <div className="card" style={{ padding: 20 }}>
        <h3 style={{ margin: '0 0 12px', fontSize: 14, fontWeight: 700, color: 'var(--txt-sec)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
          Préférences
        </h3>

        <div className="field">
          <label>Thème</label>
          <select
            className="input"
            value={local.theme}
            onChange={(e) => field('theme', e.target.value)}
            style={{ height: 40 }}
            disabled={saving}
          >
            {THEMES.map((t) => (
              <option key={t.key} value={t.key}>
                {t.label}
              </option>
            ))}
          </select>
          <p className="field-hint">Change l'apparence de l'interface et le rendu des classeurs Excel g\u00e9n\u00e9r\u00e9s.</p>
        </div>

        <div className="field">
          <label>Lignes vides (8–30)</label>
          <input
            className="input"
            type="number"
            min={8}
            max={30}
            value={local.rows}
            onChange={(e) => field('rows', parseInt(e.target.value, 10) || 15)}
            style={{ height: 40, width: 120 }}
            disabled={saving}
          />
          <p className="field-hint">Nombre de lignes d'exemple insérées dans les classeurs g\u00e9n\u00e9r\u00e9s.</p>
        </div>

        <div className="field">
          <label>Fichier de sortie</label>
          <input
            className="input"
            value={local.output_name}
            onChange={(e) => field('output_name', e.target.value)}
            placeholder="design.xlsx"
            disabled={saving}
          />
          <p className="field-hint">Nom par défaut du fichier Excel produit à la génération.</p>
        </div>

        <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', alignItems: 'center' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', fontSize: 13, color: 'var(--txt-main)', userSelect: 'none' }}>
            <input
              type="checkbox"
              checked={local.auto_open}
              onChange={(e) => field('auto_open', e.target.checked)}
              disabled={saving}
              style={{ width: 16, height: 16, accentColor: 'var(--accent)' }}
            />
            Ouvrir automatiquement après génération
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', fontSize: 13, color: 'var(--txt-main)', userSelect: 'none' }}>
            <input
              type="checkbox"
              checked={local.remember}
              onChange={(e) => field('remember', e.target.checked)}
              disabled={saving}
              style={{ width: 16, height: 16, accentColor: 'var(--accent)' }}
            />
            Mémoriser les paramètres
          </label>
        </div>
        <p className="field-hint" style={{ marginTop: 8 }}>
          Ouverture auto : le navigateur ne peut pas lancer Excel tout seul — le téléchargement démarre automatiquement ; ouvrez le fichier depuis vos téléchargements.
        </p>
        <p className="field-hint">
          Mémorisation désactivée : les changements s'appliquent à cette session uniquement et ne sont pas conservés après déconnexion.
        </p>
        <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 14 }}>
          <button type="button" className="btn btn-primary" onClick={handleSave} disabled={saving}>
            <Icon name={ICONS.save} style={{ fontSize: 14, marginRight: 6 }} />
            Enregistrer les paramètres
          </button>
        </div>
      </div>

      {/* ── AI / Ollama card ── */}
      <div className="card" style={{ padding: 20 }}>
        <h3 style={{ margin: '0 0 12px', fontSize: 14, fontWeight: 700, color: 'var(--txt-sec)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
          IA / Ollama
        </h3>
        <div className="field">
          <label>URL Ollama</label>
          <input
            className="input"
            value={local.ai_url}
            onChange={(e) => field('ai_url', e.target.value)}
            placeholder="http://localhost:11434"
            disabled={saving}
          />
        </div>
        <div className="field">
          <label>Modèle</label>
          <input
            className="input"
            value={local.ai_model}
            onChange={(e) => field('ai_model', e.target.value)}
            placeholder="llama3.1"
            disabled={saving}
          />
          <p className="field-hint">
            Utilisés par /api/generate/ai. Si Ollama est indisponible, le planificateur local prend le relais.
          </p>
        </div>
        <div style={{ display: 'flex', justifyContent: 'flex-start' }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleTestAi}
            disabled={saving || testingAi}
          >
            {testingAi ? 'Test en cours…' : 'Tester la connexion IA'}
          </button>
        </div>
      </div>

      {/* ── Data management card ── */}
      <div className="card" style={{ padding: 20 }}>
        <h3 style={{ margin: '0 0 12px', fontSize: 14, fontWeight: 700, color: 'var(--txt-sec)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
          Gestion des données
        </h3>
        <p style={{ fontSize: 12, color: 'var(--txt-sec)', margin: '0 0 14px' }}>
          Base de données : vos données sont isolées dans votre espace personnel (serveur).
        </p>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleBackup}
            disabled={saving}
          >
            <Icon name={ICONS.download} style={{ fontSize: 14, marginRight: 6 }} />
            Sauvegarder (JSON)
          </button>
          <button
            type="button"
            className="btn"
            style={{
              background: confirmReset ? 'var(--error)' : '#3A1520',
              color: '#fff',
              borderRadius: 8,
              padding: '9px 14px',
              fontSize: 12,
              fontWeight: 700,
              cursor: saving || confirmReset ? 'not-allowed' : 'pointer',
              opacity: saving || confirmReset ? 0.6 : 1,
            }}
            disabled={saving || confirmReset}
            onClick={handleResetConfirm}
          >
            {confirmReset ? 'Confirmer l\'effacement' : 'Réinitialiser les données'}
          </button>
          {confirmReset && (
            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              <span style={{ fontSize: 12, color: 'var(--txt-mut)' }}>Effacer toutes vos données (clients, produits, stock, factures, templates) ? Vos paramètres sont conservés.</span>
              <button
                type="button"
                className="btn btn-primary"
                onClick={handleReset}
                disabled={saving}
              >
                Tout effacer
              </button>
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => setConfirmReset(false)}
              >
                Annuler
              </button>
            </div>
          )}
        </div>
      </div>

      {/* ── About card ── */}
      <div className="card" style={{ padding: 20 }}>
        <h3 style={{ margin: '0 0 10px', fontSize: 14, fontWeight: 700, color: 'var(--txt-sec)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
          À propos
        </h3>
        <p style={{ fontSize: 12, color: 'var(--txt-sec)', margin: '0 0 14px' }}>
          {`ExcelDesignerPro • v2.0 — Studio de modèles Excel.`}
        </p>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => setAboutOpen(true)}
          disabled={saving}
        >
          <Icon name={ICONS.info} style={{ fontSize: 14, marginRight: 6 }} />
          Ouvrir la fenêtre À propos
        </button>
      </div>

      {saving && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12, color: 'var(--txt-sec)' }}>
          <span className="icon" style={{ fontSize: 12, animation: 'spin 1s linear infinite' }}>…</span>
          Enregistrement…
        </div>
      )}

      {/* About modal */}
      {aboutOpen && (
        <div className="modal-overlay" onClick={() => setAboutOpen(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <span className="modal-title">À propos</span>
              <button type="button" className="icon-btn" onClick={() => setAboutOpen(false)}>
                <Icon name={ICONS.close} style={{ fontSize: 14 }} />
              </button>
            </div>
            <div className="modal-body" style={{ fontSize: 13, color: 'var(--txt-sec)', lineHeight: 1.6 }}>
              <div style={{ fontWeight: 700, color: 'var(--txt-main)', marginBottom: 6 }}>
                ExcelDesignerPro <span style={{ color: 'var(--accent-hover)', fontSize: 11 }}>v2.0</span>
              </div>
              <div>Application gratuite. Authentification réelle. Données privées et isolées par utilisateur.</div>
              <div style={{ marginTop: 10, color: 'var(--txt-mut)', fontSize: 11, fontStyle: 'italic' }}>
                Thème, lignes, fichier de sortie, ouverture automatique, dernière page, URL IA et modèle IA sont conservés pour votre compte lorsque la mémorisation est activée.
              </div>
            </div>
            <div className="modal-footer">
              <button type="button" className="btn btn-primary" onClick={() => setAboutOpen(false)}>
                Fermer
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function Icon({ name, className, style }: { name: string; className?: string; style?: React.CSSProperties }) {
  return <span className={`icon ${className || ''}`.trim()} style={style} aria-hidden="true">{name}</span>
}
