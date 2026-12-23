import { useEffect, useMemo, useState } from 'react'
import * as api from '../app/api'
import type { DashboardResponse } from '../app/api'
import '../styles/index.css'

const ICONS: Record<string, string> = {
  rapports: '\uE8A9',
  export: '\uE896',
  pdf: '\uE8A5',
  save: '\uE74E',
  warning: '\uE7BA',
  empty: '\uE8A5',
}

function Icon({ name, className, style }: { name: string; className?: string; style?: React.CSSProperties }) {
  return <span className={`icon ${className || ''}`.trim()} style={style} aria-hidden="true">{name}</span>
}

function formatMoney(value: number): string {
  return Number(value || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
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

export default function Reports({ user }: { user: { id: number; display_name: string } }) {
  const [data, setData] = useState<DashboardResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<Notice | null>(null)

  useEffect(() => {
    setLoading(true)
    setError(null)
    api.getDashboard()
      .then((result) => { setData(result); setLoading(false) })
      .catch((err) => { setError(err instanceof Error ? err.message : 'Impossible de charger les rapports.'); setLoading(false) })
  }, [])

  function clearNotice() { setNotice(null) }

  function showNotice(kind: Notice['kind'], text: string) {
    setNotice({ kind, text })
    window.setTimeout(clearNotice, 5000)
  }

  async function handleExport(kind: 'excel' | 'pdf' | 'backup') {
    setNotice(null)
    if (!data || data.total_records === 0) {
      showNotice('error', "Aucune donn?e ? exporter.")
      return
    }
    try {
      let blob: Blob
      let filename: string
      let successMsg: string
      if (kind === 'excel') {
        blob = await api.downloadAllExcel()
        filename = 'donnees_completes.xlsx'
        successMsg = 'Export Excel termin? avec succ?s.'
      } else if (kind === 'pdf') {
        blob = await api.downloadAllPdf()
        filename = 'rapport_complet.pdf'
        successMsg = 'Export PDF termin? avec succ?s.'
      } else {
        blob = await api.downloadBackupJson()
        filename = 'admin_data_backup.json'
        successMsg = 'Sauvegarde JSON cr??e avec succ?s.'
      }
      saveBlob(blob, filename)
      showNotice('success', successMsg)
    } catch (err) {
      showNotice('error', err instanceof Error ? err.message : 'Export impossible.')
    }
  }

  async function handleEntityExport(entityType: 'client' | 'produit' | 'stock' | 'facture', format: 'excel' | 'pdf') {
    setNotice(null)
    const stat = data?.stats?.[entityType]
    const row = data?.breakdown?.find((b) => b.type === entityType)
    const label = row?.label || entityType
    const count = row?.count ?? stat?.total ?? 0
    if (count === 0) {
      showNotice('error', `Aucune donn?e ? exporter pour ${label}.`)
      return
    }
    const actions = {
      client: { excel: api.downloadClientsExcel, pdf: api.downloadClientsPdf, name: 'clients_export' },
      produit: { excel: api.downloadProductsExcel, pdf: api.downloadProductsPdf, name: 'produits_export' },
      stock: { excel: api.downloadStockExcel, pdf: api.downloadStockPdf, name: 'stock_export' },
      facture: { excel: api.downloadInvoicesExcel, pdf: api.downloadInvoicesPdf, name: 'factures_export' },
    } as const
    const action = actions[entityType]
    try {
      const blob = format === 'excel' ? await action.excel() : await action.pdf()
      const filename = `${action.name}.${format === 'excel' ? 'xlsx' : 'pdf'}`
      saveBlob(blob, filename)
      showNotice('success', `Export ${format.toUpperCase()} ${label} termin? avec succ?s.`)
    } catch (err) {
      showNotice('error', err instanceof Error ? err.message : 'Export impossible.')
    }
  }

  if (loading) {
    return (
      <div className="dash-state">
        <span className="icon" style={{ fontSize: 26 }}>{ICONS.empty}</span>
        <strong>Chargement des rapports...</strong>
        <span>Lecture de vos données et statistiques privées.</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="dash-state">
        <Icon name={ICONS.warning} style={{ fontSize: 26, color: 'var(--warning)' }} />
        <strong>Erreur de chargement</strong>
        <span>{error}</span>
        <button type="button" className="btn btn-secondary" onClick={() => window.location.reload()}>Réessayer</button>
      </div>
    )
  }

  const total = data?.total_records || 0
  const stats = data?.stats || {}
  const cards = data?.cards || []
  const activity = data?.activity || []

  return (
    <div className="reports-page">
      {notice && (
        <div className={notice.kind === 'error' ? 'form-error' : 'form-success'} style={{ marginBottom: 16 }} role="status">
          {notice.text}
        </div>
      )}

      <div className="card page-banner">
        <div className="banner-left">
          <div className="banner-icon"><Icon name={ICONS.rapports} /></div>
          <div>
            <h2 className="banner-title">Rapports</h2>
            <p className="banner-sub">Exportez vos données et suivez vos statistiques</p>
          </div>
        </div>
      </div>

      {/* Export center card */}
      <div className="card reports-export-card">
        <div className="reports-section-head">
          <div className="reports-section-icon"><Icon name={ICONS.export} /></div>
          <div>
            <h3 className="reports-section-title">Exporter les données</h3>
            <p className="reports-section-sub">Générez un classeur Excel, un rapport PDF ou une sauvegarde JSON de toutes vos données privées.</p>
          </div>
        </div>
        <div className="reports-export-actions">
          <button
            type="button"
            className="btn btn-primary"
            disabled={total === 0}
            onClick={() => handleExport('excel')}
          >
            <Icon name={ICONS.export} /> <span>{total === 0 ? 'Aucune donnée' : 'Exporter Excel'}</span>
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={total === 0}
            onClick={() => handleExport('pdf')}
          >
            <Icon name={ICONS.pdf} /> <span>{total === 0 ? 'Aucune donnée' : 'Exporter PDF'}</span>
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={total === 0}
            onClick={() => handleExport('backup')}
          >
            <Icon name={ICONS.save} /> <span>{total === 0 ? 'Aucune donnée' : 'Sauvegarde JSON'}</span>
          </button>
          <span className="reports-export-hint">
            {total === 0 ? "Aucune donnée disponible pour l'export." : `Export inclut ${total} enregistrement(s) sur tous les types.`}
          </span>
        </div>
      </div>

      {/* Per-entity exports */}
      <div className="card reports-activity-card" style={{ marginBottom: 24 }}>
        <div className="reports-section-head">
          <div className="reports-section-icon"><Icon name={ICONS.export} /></div>
          <div>
            <h3 className="reports-section-title">Exports par entit?</h3>
            <p className="reports-section-sub">Exportez chaque type d'enregistrement s?par?ment en Excel ou PDF.</p>
          </div>
        </div>
        <div className="dash-table-scroll">
          <table className="dash-table">
            <thead>
              <tr><th>Entit?</th><th>Enregistrements</th><th>Montant total</th><th>Actions</th></tr>
            </thead>
            <tbody>
              {(['client', 'produit', 'stock', 'facture'] as const).map((entityType, index) => {
                const stat = stats[entityType]
                const row = data?.breakdown?.find((b) => b.type === entityType)
                const label = row?.label || entityType
                const count = row?.count ?? stat?.total ?? 0
                const totalAmount = stat?.montant || 0
                return (
                  <tr key={entityType} className={index % 2 ? 'dash-row-alt' : undefined}>
                    <td>{label}</td>
                    <td>{count}</td>
                    <td>{formatMoney(totalAmount)}</td>
                    <td>
                      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                        <button
                          type="button"
                          className="btn btn-secondary"
                          disabled={count === 0}
                          onClick={() => handleEntityExport(entityType, 'excel')}
                        >
                          <Icon name={ICONS.export} /> <span>Excel</span>
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary"
                          disabled={count === 0}
                          onClick={() => handleEntityExport(entityType, 'pdf')}
                        >
                          <Icon name={ICONS.pdf} /> <span>PDF</span>
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Statistics cards */}
      <div className="reports-stat-cards">
        {cards.map((card) => (
          <StatCard
            key={card.key}
            icon={ICONS.rapports}
            label={card.label}
            value={card.value}
            unit={card.unit}
            accent="var(--accent)"
            count={card.key === 'facture' ? parseInt(card.value, 10) : undefined}
          />
        ))}
      </div>

      {/* Activity journal */}
      <div className="card reports-activity-card">
        <div className="reports-section-head">
          <div className="reports-section-icon"><Icon name={ICONS.rapports} /></div>
          <div>
            <h3 className="reports-section-title">Journal d'activité</h3>
            <p className="reports-section-sub">Actions et événements récents de votre espace.</p>
          </div>
        </div>
        <div className="dash-table-scroll">
          <table className="dash-table dash-activity-table">
            <thead>
              <tr><th>Date</th><th>Utilisateur</th><th>Action</th><th>Détails</th></tr>
            </thead>
            <tbody>
              {activity.length === 0 ? (
                <tr>
                  <td colSpan={4}>
                    <div className="dash-activity-empty">
                      <Icon name={ICONS.empty} style={{ fontSize: 20 }} />
                      <strong>Aucune activité récente</strong>
                      <span>Les actions de l'application apparaîtront ici</span>
                    </div>
                  </td>
                </tr>
              ) : activity.map((event, index) => (
                <tr key={event.id} className={index % 2 ? 'dash-row-alt' : undefined}>
                  <td>{(event.ts || '').replace('T', ' ').slice(0, 19)}</td>
                  <td>{event.user}</td>
                  <td><span className="dash-action-chip dash-action-neutral">{event.action || '—'}</span></td>
                  <td>{event.details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
