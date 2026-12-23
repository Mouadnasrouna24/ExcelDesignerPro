import { useEffect, useState } from 'react'
import * as api from '../app/api'
import type {
  DashboardBreakdownRow,
  DashboardCard,
  DashboardInvoice,
  DashboardResponse,
  FeaturedTemplate,
} from '../app/api'
import '../styles/dashboard.css'

const ICONS: Record<string, string> = {
  template: '\uE8A5',
  client: '\uE77B',
  produit: '\uE7B8',
  stock: '\uE7B8',
  facture: '\uEA18',
  money: '\uE8AF',
  check: '\uE73E',
  add: '\uE710',
  generer: '\uE768',
  export: '\uE896',
  pdf: '\uE8AD',
  library: '\uE8A5',
  clock: '\uE823',
  empty: '\uE7C3',
  pin: '\uE839',
  warning: '\uE7BA',
}

const CARD_ICONS: Record<string, string> = {
  template: ICONS.template,
  client: ICONS.client,
  produit: ICONS.produit,
  stock: ICONS.stock,
  facture: ICONS.facture,
  montant: ICONS.money,
  actifs: ICONS.check,
}

const CARD_COLORS: Record<string, string> = {
  template: 'var(--accent)',
  client: 'var(--success)',
  produit: 'var(--purple)',
  stock: 'var(--accent2)',
  facture: 'var(--warning)',
  montant: 'var(--accent)',
  actifs: 'var(--success)',
}

const TYPE_COLORS: Record<string, string> = {
  template: '#2563EB',
  client: '#10B981',
  produit: '#8B5CF6',
  stock: '#06B6D4',
  facture: '#F59E0B',
}

const TEMPLATE_COLORS = ['#06B6D4', '#F59E0B', '#10B981', '#2563EB']

type Notice = { kind: 'error' | 'success'; text: string }

function Icon({ name, className, style }: { name: string; className?: string; style?: React.CSSProperties }) {
  return <span className={`icon ${className || ''}`.trim()} style={style} aria-hidden="true">{name}</span>
}

function formatMoney(value: number): string {
  return Number(value || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function shortAmount(value: number): string {
  const amount = Number(value || 0)
  return Math.abs(amount) >= 100
    ? amount.toLocaleString('en-US', { maximumFractionDigits: 0 })
    : amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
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

function SectionHeading({
  icon,
  title,
  subtitle,
  action,
}: {
  icon: string
  title: string
  subtitle?: string
  action?: React.ReactNode
}) {
  return (
    <div className="dash-section-heading">
      <div className="dash-heading-main">
        <Icon name={icon} className="dash-heading-icon" />
        <div>
          <h3>{title}</h3>
          {subtitle && <p>{subtitle}</p>}
        </div>
      </div>
      {action}
    </div>
  )
}

function StatCard({ card }: { card: DashboardCard }) {
  const color = CARD_COLORS[card.key] || 'var(--accent)'
  const progress = Math.max(0, Math.min(1, Number(card.progress) || 0)) * 100
  return (
    <div className="dash-stat-card" style={{ ['--card-accent' as string]: color }}>
      <div className="dash-stat-icon"><Icon name={CARD_ICONS[card.key] || ICONS.template} /></div>
      <div className="dash-stat-label">{card.label}</div>
      <div className="dash-stat-value" data-long={card.value.length > 9}>
        {card.value}
        {card.unit && <span className="dash-stat-unit">{card.unit}</span>}
      </div>
      <div className="dash-stat-chip">{card.chip}</div>
      <div className="dash-progress"><span style={{ width: `${progress}%` }} /></div>
    </div>
  )
}

function Donut({ rows, total }: { rows: DashboardBreakdownRow[]; total: number }) {
  const radius = 70
  const circumference = 2 * Math.PI * radius
  const gap = (2 / 360) * circumference
  let offset = 0
  const segments = rows.filter((row) => row.count > 0).map((row) => {
    const full = (row.count / total) * circumference
    const length = Math.max(0, full - gap)
    const segment = (
      <circle
        key={row.type}
        cx={90}
        cy={90}
        r={radius}
        fill="none"
        stroke={TYPE_COLORS[row.type] || '#64748B'}
        strokeWidth={26}
        strokeDasharray={`${length} ${circumference - length}`}
        strokeDashoffset={-offset}
        transform="rotate(-90 90 90)"
      />
    )
    offset += full
    return segment
  })

  return (
    <div className="dash-donut-wrap">
      <svg viewBox="0 0 180 180" className="dash-donut" role="img" aria-label={`Répartition de ${total} enregistrements`}>
        <circle cx={90} cy={90} r={radius} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth={26} />
        {segments}
        <text x={90} y={84} textAnchor="middle" className="dash-donut-caption">Total</text>
        <text x={90} y={106} textAnchor="middle" className="dash-donut-total">{total}</text>
      </svg>
    </div>
  )
}

function BreakdownTable({ rows, total }: { rows: DashboardBreakdownRow[]; total: number }) {
  return (
    <table className="dash-table dash-breakdown-table">
      <thead>
        <tr><th>Type</th><th>Nombre</th><th>Pourcentage</th></tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.type}>
            <td><span className="dash-type-dot" style={{ background: TYPE_COLORS[row.type] || '#64748B' }} />{row.label}</td>
            <td>{row.count}</td>
            <td style={{ color: TYPE_COLORS[row.type] || 'var(--txt-sec)' }}>{total ? row.percentage : '0.0%'}</td>
          </tr>
        ))}
      </tbody>
      <tfoot>
        <tr><td>Total</td><td>{total}</td><td>100.0%</td></tr>
      </tfoot>
    </table>
  )
}

function InvoiceChart({ chart }: { chart: DashboardResponse['chart'] }) {
  if (chart.invoices.length === 0) {
    return (
      <div className="chart-empty">
        <Icon name={ICONS.empty} style={{ fontSize: 22 }} />
        <strong>Aucune facture disponible</strong>
        <span>Les montants des factures apparaîtront ici</span>
      </div>
    )
  }

  const width = 520
  const height = 190
  const padL = 52
  const padR = 10
  const padT = 30
  const padB = 40
  const plotW = width - padL - padR
  const plotH = height - padT - padB
  const baseY = height - padB
  const slot = plotW / chart.invoices.length
  const barW = Math.min(44, Math.max(18, slot * 0.52))
  const axisMax = chart.nice_max > 0 ? chart.nice_max : 1

  return (
    <div className="dash-bar-chart">
      <svg viewBox={`0 0 ${width} ${height}`} className="dash-bar-svg" role="img" aria-label="Montants des factures">
        <defs>
          <linearGradient id="edp-invoice-bar" x1="0" y1="1" x2="0" y2="0">
            <stop offset="0%" stopColor="#162C71" />
            <stop offset="100%" stopColor="#2563EB" />
          </linearGradient>
        </defs>
        {[0, 1, 2, 3, 4].map((i) => {
          const gy = baseY - (plotH * i) / 4
          return (
            <g key={i}>
              <line x1={padL} y1={gy} x2={width - padR} y2={gy} stroke={i === 0 ? 'rgba(255,255,255,0.14)' : 'rgba(255,255,255,0.06)'} />
              <text x={padL - 6} y={gy + 3} textAnchor="end" className="dash-axis-label">{shortAmount((axisMax * i) / 4)}</text>
            </g>
          )
        })}
        {chart.invoices.map((invoice, index) => (
          <InvoiceBar key={invoice.id} invoice={invoice} index={index} slot={slot} barW={barW} baseY={baseY} plotH={plotH} axisMax={axisMax} />
        ))}
      </svg>
      <div className="dash-chart-footer">{chart.footer}</div>
    </div>
  )
}

function InvoiceBar({
  invoice,
  index,
  slot,
  barW,
  baseY,
  plotH,
  axisMax,
}: {
  invoice: DashboardInvoice
  index: number
  slot: number
  barW: number
  baseY: number
  plotH: number
  axisMax: number
}) {
  const amount = Number(invoice.amount) || 0
  const rawHeight = (plotH * amount) / axisMax
  const barHeight = Math.min(Math.max(rawHeight, amount > 0 ? 3 : 2), plotH - 4)
  const x = 52 + slot * index + (slot - barW) / 2
  const y = baseY - barHeight
  const center = x + barW / 2
  return (
    <g>
      <rect x={x} y={y} width={barW} height={barHeight} rx={4} fill="url(#edp-invoice-bar)" />
      {amount > 0 && <text x={center} y={y - 12} textAnchor="middle" className="dash-bar-value">{invoice.short_amount}</text>}
      <text x={center} y={baseY + 14} textAnchor="middle" className="dash-bar-label">{invoice.short_name}</text>
    </g>
  )
}

function actionTone(action: string): string {
  const normalized = (action || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  if (normalized.includes('creation') || normalized.includes('initialisation')) return 'success'
  if (normalized.includes('suppression') || normalized.includes('reinitialisation')) return 'error'
  if (normalized.includes('export')) return 'warning'
  if (normalized.includes('modification')) return 'accent'
  if (normalized.includes('sauvegarde') || normalized.includes('generation')) return 'accent2'
  return 'neutral'
}

function formatTimestamp(ts: string): string {
  return (ts || '').replace('T', ' ').slice(0, 19)
}

export default function Dashboard({ onNavigate }: { onNavigate: (page: 'client' | 'facture' | 'stock' | 'generer' | 'template') => void }) {
  const [data, setData] = useState<DashboardResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [activityLimit, setActivityLimit] = useState(8)
  const [busyAction, setBusyAction] = useState<string | null>(null)
  const [notice, setNotice] = useState<Notice | null>(null)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError(null)
    api.getDashboard()
      .then((result) => { if (active) setData(result) })
      .catch((err) => { if (active) setError(err instanceof Error ? err.message : 'Impossible de charger le tableau de bord.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [reloadKey])

  async function runAction(key: string, task: () => Promise<Blob>, filename: string, success: string) {
    setNotice(null)
    setBusyAction(key)
    try {
      const blob = await task()
      saveBlob(blob, filename)
      setNotice({ kind: 'success', text: success })
    } catch (err) {
      setNotice({ kind: 'error', text: err instanceof Error ? err.message : 'Action impossible.' })
    } finally {
      setBusyAction(null)
    }
  }

  function exportAll(kind: 'excel' | 'pdf') {
    if (!data || data.total_records === 0) {
      setNotice({ kind: 'error', text: 'Aucune donnée à exporter.' })
      return
    }
    if (kind === 'excel') {
      void runAction(
        'excel',
        api.downloadAllExcel,
        'donnees_completes.xlsx',
        'Export Excel terminé avec succès.',
      )
    } else {
      void runAction(
        'pdf',
        api.downloadAllPdf,
        'rapport_complet.pdf',
        'Export PDF terminé avec succès.',
      )
    }
  }

  function generateTemplate(template: FeaturedTemplate) {
    void runAction(
      `tpl-${template.id}`,
      () => api.generateTemplateExcel(template.id),
      `${template.id}.xlsx`,
      `Template « ${template.name} » généré avec succès.`,
    )
  }

  if (loading) {
    return (
      <div className="dash-state">
        <div className="spinner" />
        <strong>Chargement du tableau de bord...</strong>
        <span>Lecture de vos enregistrements privés.</span>
      </div>
    )
  }

  if (error || !data) {
    return (
      <div className="dash-state">
        <Icon name={ICONS.warning} style={{ fontSize: 26, color: 'var(--warning)' }} />
        <strong>Erreur de chargement</strong>
        <span>{error || 'Données indisponibles.'}</span>
        <button type="button" className="btn btn-secondary" onClick={() => setReloadKey((value) => value + 1)}>Réessayer</button>
      </div>
    )
  }

  const total = data.total_records
  const activity = activityLimit === 50 ? data.activity : data.activity.slice(0, 8)

  return (
    <div className="dashboard-root">
      <div className="card dash-hero">
        <div className="dash-hero-left">
          <div className="dash-hero-icon"><Icon name={ICONS.template} /></div>
          <div>
            <h2 className="dash-hero-title">
              <span>Tableau de Bord</span>
              <span className="dash-hero-sep">—</span>
              <span>ExcelDesigner <span className="dash-pro">PRO</span></span>
            </h2>
            <p className="dash-hero-sub">Gestion commerciale, suivi du stock et création de classeurs Excel professionnels</p>
          </div>
        </div>
        <div className="dash-hero-pills">
          <div className="pill"><span className="dot" /> <strong>Système En Ligne</strong></div>
          <div className="pill"><Icon name={ICONS.pin} /> Stockage Local Sécurisé</div>
        </div>
      </div>

      {notice && (
        <div className={notice.kind === 'error' ? 'form-error' : 'form-success'} role="status">{notice.text}</div>
      )}

      <div className="dash-stat-grid">
        {data.cards.map((card) => <StatCard key={card.key} card={card} />)}
      </div>

      <div className="dash-section-block">
        <SectionHeading
          icon={ICONS.warning}
          title="Actions rapides"
          subtitle="Créez, exportez et gérez en un clic"
        />
        <div className="dash-quick-grid">
          <button type="button" className="dash-quick-btn dash-quick-primary" onClick={() => onNavigate('client')}>
            <Icon name={ICONS.add} /><span>+ Client</span>
          </button>
          <button type="button" className="dash-quick-btn dash-quick-primary" onClick={() => onNavigate('facture')}>
            <Icon name={ICONS.add} /><span>+ Facture</span>
          </button>
          <button type="button" className="dash-quick-btn dash-quick-primary" onClick={() => onNavigate('stock')}>
            <Icon name={ICONS.add} /><span>+ Stock</span>
          </button>
          <button type="button" className="dash-quick-btn" onClick={() => onNavigate('generer')}>
            <Icon name={ICONS.generer} /><span>Studio Excel</span>
          </button>
          <button type="button" className="dash-quick-btn" disabled={busyAction === 'excel'} onClick={() => exportAll('excel')}>
            <Icon name={ICONS.export} /><span>{busyAction === 'excel' ? 'Export...' : 'Exporter Excel'}</span>
          </button>
          <button type="button" className="dash-quick-btn" disabled={busyAction === 'pdf'} onClick={() => exportAll('pdf')}>
            <Icon name={ICONS.pdf} /><span>{busyAction === 'pdf' ? 'Export...' : 'Exporter PDF'}</span>
          </button>
        </div>
      </div>

      <div className="dash-section-block">
        <SectionHeading
          icon={ICONS.library}
          title="Modèles Recommandés & Accès Rapide"
          action={
            <button type="button" className="dash-link" onClick={() => onNavigate('template')}>Voir toute la bibliothèque →</button>
          }
        />
        <div className="dash-template-grid">
          {data.featured_templates.map((template, index) => (
            <div className="dash-template-card" key={template.id} style={{ ['--template-accent' as string]: TEMPLATE_COLORS[index % TEMPLATE_COLORS.length] }}>
              <div className="dash-template-category">{template.category.toUpperCase()}</div>
              <h4>{template.name}</h4>
              <p>{template.description}</p>
              <div className="dash-template-actions">
                <button type="button" className="btn btn-secondary" onClick={() => onNavigate('generer')}>Personnaliser</button>
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={busyAction === `tpl-${template.id}`}
                  onClick={() => generateTemplate(template)}
                >
                  <Icon name={ICONS.export} />
                  <span>{busyAction === `tpl-${template.id}` ? 'Génération...' : 'Générer Excel'}</span>
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="dash-chart-grid">
        <div className="card dash-chart-card">
          <SectionHeading
            icon={ICONS.export}
            title="Répartition des données"
            subtitle="Enregistrements par type (données réelles)"
          />
          {total === 0 ? (
            <div className="chart-empty">
              <Icon name={ICONS.empty} style={{ fontSize: 22 }} />
              <strong>Aucune donnée disponible</strong>
              <span>Ajoutez des enregistrements pour afficher la répartition</span>
            </div>
          ) : (
            <Donut rows={data.breakdown} total={total} />
          )}
          <BreakdownTable rows={data.breakdown} total={total} />
        </div>

        <div className="card dash-chart-card">
          <SectionHeading
            icon={ICONS.money}
            title="Répartition des montants (Factures)"
            subtitle="Montants réels enregistrés (les plus élevés)"
          />
          <InvoiceChart chart={data.chart} />
        </div>
      </div>

      <div className="card dash-activity-card">
        <SectionHeading
          icon={ICONS.clock}
          title="Journal d'activité"
          subtitle="Actions et événements récents"
          action={
            data.activity.length > 8 ? (
              <button
                type="button"
                className="dash-link"
                onClick={() => setActivityLimit((value) => (value === 8 ? 50 : 8))}
              >
                Voir tout →
              </button>
            ) : undefined
          }
        />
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
                  <td>{formatTimestamp(event.ts)}</td>
                  <td>{event.user}</td>
                  <td><span className={`dash-action-chip dash-action-${actionTone(event.action)}`}>{event.action || '—'}</span></td>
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
