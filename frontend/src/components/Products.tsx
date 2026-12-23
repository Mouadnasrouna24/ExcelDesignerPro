import { useEffect, useMemo, useRef, useState } from 'react'
import * as api from '../app/api'
import type { Product, ProductCreate } from '../app/api'
import '../styles/index.css'

const ICONS: Record<string, string> = {
  produit: '\uE7B8',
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
}

const PRODUCT_CATEGORIES = [
  'Logiciel', 'Service', 'Matériel', 'Formation', 'Abonnement', 'Licence', 'Autre',
]

const PRODUCT_STATUTS = ['Actif', 'Inactif', 'En attente']

const STATUT_TONE: Record<string, { color: string; bg: string }> = {
  Actif: { color: 'var(--success)', bg: '#123326' },
  Inactif: { color: 'var(--error)', bg: '#3A1520' },
  'En attente': { color: 'var(--warning)', bg: '#3A2E12' },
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

function parseMontant(raw: string): { value: number; error: boolean } {
  const cleaned = (raw || '').replace(/\s/g, '').replace(',', '.')
  if (cleaned === '') return { value: 0.0, error: false }
  const parsed = Number(cleaned)
  if (!Number.isFinite(parsed)) return { value: 0.0, error: true }
  return { value: Math.round(parsed * 100) / 100, error: false }
}

function parseDate(raw: string): { value: string; error: boolean } {
  const d = (raw || '').trim()
  if (!d) return { value: '', error: true }
  const iso = /^\d{4}-\d{2}-\d{2}$/.test(d)
  const fr = /^\d{2}\/\d{2}\/\d{4}$/.test(d)
  if (iso) return { value: d, error: false }
  if (fr) {
    const [dd, mm, yyyy] = d.split('/')
    const value = `${yyyy}-${mm}-${dd}`
    const test = new Date(value + 'T00:00:00')
    if (!Number.isNaN(test.getTime()) && test.getFullYear() === Number(yyyy)
      && test.getMonth() + 1 === Number(mm) && test.getDate() === Number(dd)) {
      return { value, error: false }
    }
    return { value: '', error: true }
  }
  return { value: '', error: true }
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

export default function Products({ user }: { user: { id: number; display_name: string } }) {
  const [products, setProducts] = useState<Product[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<Notice | null>(null)

  // Filters
  const [search, setSearch] = useState('')
  const [catFilter, setCatFilter] = useState('Toutes les catégories')
  const [statFilter, setStatFilter] = useState('Tous les statuts')

  // Form (add / edit)
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<Product | null>(null)
  const [formBusy, setFormBusy] = useState(false)
  const [formError, setFormError] = useState('')
  const nomRef = useRef<HTMLInputElement | null>(null)

  const formNom = useRef('')
  const formCat = useRef('Logiciel')
  const formDesc = useRef('')
  const formDate = useRef('')
  const formMontant = useRef('')
  const formStatut = useRef('Actif')

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    const cat = catFilter === 'Toutes les catégories' ? '' : catFilter
    const st = statFilter === 'Tous les statuts' ? '' : statFilter
    return products.filter((rec) => {
      if (cat && rec.categorie !== cat) return false
      if (st && rec.statut !== st) return false
      if (q) {
        const hay = [
          rec.business_id, rec.nom, rec.categorie, rec.description,
          rec.date, rec.statut,
        ].join(' ').toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [products, search, catFilter, statFilter])

  const stats = useMemo(() => {
    const total = filtered.length
    const montant = filtered.reduce((sum, r) => sum + Number(r.montant || 0), 0)
    const actifs = filtered.filter((r) => r.statut === 'Actif').length
    const inactifs = filtered.filter((r) => r.statut === 'Inactif').length
    return { total, montant, actifs, inactifs }
  }, [filtered])

  useEffect(() => {
    setLoading(true)
    setError(null)
    api.getProducts()
      .then((data) => { setProducts(data); setLoading(false) })
      .catch((err) => { setError(err instanceof Error ? err.message : 'Impossible de charger les produits.'); setLoading(false) })
  }, [])

  function clearNotice() { setNotice(null) }

  function showNotice(kind: Notice['kind'], text: string) {
    setNotice({ kind, text })
    window.setTimeout(clearNotice, 5000)
  }

  async function handleExport(kind: 'excel' | 'pdf') {
    setNotice(null)
    if (filtered.length === 0) {
      showNotice('error', "Aucune donn?e ? exporter.")
      return
    }
    try {
      const ids = filtered.map((r) => r.business_id)
      const blob = kind === 'excel'
        ? await api.downloadProductsExcel(ids)
        : await api.downloadProductsPdf(ids)
      const filename = kind === 'excel' ? 'produits_export.xlsx' : 'produits_export.pdf'
      saveBlob(blob, filename)
      showNotice('success', kind === 'excel' ? 'Export Excel termin? avec succ?s.' : 'Export PDF termin? avec succ?s.')
    } catch (err) {
      showNotice('error', err instanceof Error ? err.message : 'Export impossible.')
    }
  }

  async function handleGenerateWorkbook() {
    setNotice(null)
    if (filtered.length === 0) {
      showNotice('error', "Aucune donn?e ? inclure dans le classeur.")
      return
    }
    try {
      const ids = filtered.map((r) => r.business_id)
      const blob = await api.generateRecordsWorkbook('produit', ids)
      saveBlob(blob, 'produits_classeur.xlsx')
      showNotice('success', 'Classeur Excel g?n?r? avec succ?s.')
    } catch (err) {
      showNotice('error', err instanceof Error ? err.message : 'G?n?ration impossible.')
    }
  }

  function openForm(record: Product | null) {
    setFormError('')
    setEditing(record)
    if (record) {
      formNom.current = record.nom
      formCat.current = record.categorie
      formDesc.current = record.description
      formDate.current = record.date
      formMontant.current = formatMoney(record.montant)
      formStatut.current = record.statut
    } else {
      const today = new Date().toISOString().slice(0, 10)
      formNom.current = ''
      formCat.current = PRODUCT_CATEGORIES[0]
      formDesc.current = ''
      formDate.current = today
      formMontant.current = ''
      formStatut.current = 'Actif'
    }
    setFormOpen(true)
    window.setTimeout(() => nomRef.current?.focus(), 150)
  }

  function closeForm() {
    setFormOpen(false)
    setEditing(null)
    setFormError('')
  }

  function collectForm(): { errors: string[]; values: ProductCreate } | null {
    const errors: string[] = []
    const nom = formNom.current.trim()
    const categorie = formCat.current.trim() || 'Logiciel'
    const description = formDesc.current.trim()
    const date = parseDate(formDate.current)
    const montant = parseMontant(formMontant.current)
    const statut = formStatut.current.trim() || 'Actif'

    if (!nom) errors.push("Le champ « Nom » est obligatoire.")
    if (!categorie) formCat.current = 'Logiciel'
    if (date.error) errors.push(date.value ? 'Date invalide (format attendu : AAAA-MM-JJ).' : 'La date est obligatoire.')
    if (montant.error) errors.push('Montant invalide (nombre attendu).')
    if (!PRODUCT_STATUTS.includes(statut)) formStatut.current = 'Actif'

    if (errors.length) {
      setFormError(errors.join('\n'))
      return null
    }
    return {
      errors,
      values: {
        nom,
        categorie,
        description,
        date: date.value,
        montant: montant.value,
        statut,
      },
    }
  }

  async function saveForm() {
    const collected = collectForm()
    if (!collected) return
    const { values } = collected
    setFormBusy(true)
    setFormError('')
    try {
      if (editing) {
        await api.updateProduct(editing.id, values)
        showNotice('success', `Produit « ${values.nom} » modifié.`)
      } else {
        const created = await api.createProduct(values)
        showNotice('success', `Produit « ${values.nom} » créé. (ID ${created.business_id})`)
      }
      closeForm()
      await refresh()
    } catch (err) {
      setFormBusy(false)
      setFormError(err instanceof Error ? err.message : 'Impossible d\'enregistrer le produit.')
    }
  }

  async function refresh() {
    setLoading(true)
    setError(null)
    try {
      const data = await api.getProducts()
      setProducts(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Impossible de charger les produits.')
    } finally {
      setLoading(false)
    }
  }

  function handleDelete(record: Product) {
    setEditing(null)
    const confirmed = window.confirm(
      `Voulez-vous vraiment supprimer le produit « ${record.nom} » (ID ${record.business_id}) ?\nCette action est irréversible.`
    )
    if (!confirmed) return
    setFormBusy(true)
    api.deleteProduct(record.id)
      .then(() => {
        showNotice('success', `Produit « ${record.nom} » supprimé.`)
        return refresh()
      })
      .catch((err) => {
        setFormBusy(false)
        showNotice('error', err instanceof Error ? err.message : 'Suppression impossible.')
      })
      .finally(() => setFormBusy(false))
  }

  if (loading) {
    return (
      <div className="dash-state">
        <span className="icon" style={{ fontSize: 26 }}>{ICONS.empty}</span>
        <strong>Chargement des produits...</strong>
        <span>Lecture de votre catalogue produits et services privé.</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="dash-state">
        <Icon name={ICONS.warning} style={{ fontSize: 26, color: 'var(--warning)' }} />
        <strong>Erreur de chargement</strong>
        <span>{error}</span>
        <button type="button" className="btn btn-secondary" onClick={refresh}>Réessayer</button>
      </div>
    )
  }

  const tone = STATUT_TONE

  return (
    <div className="products-page">
      {notice && (
        <div className={notice.kind === 'error' ? 'form-error' : 'form-success'} style={{ marginBottom: 16 }} role="status">
          {notice.text}
        </div>
      )}

      <div className="products-toolbar">
        <div className="toolbar-left">
          <button
            type="button"
            className="btn btn-primary"
            disabled={formBusy}
            onClick={() => openForm(null)}
          >
            <Icon name={ICONS.add} /> <span>+ Nouveau Produit</span>
          </button>
          <button type="button" className="btn btn-secondary" onClick={() => handleExport('excel')}>
            <Icon name={ICONS.export} /> <span>Exporter Excel</span>
          </button>
          <button type="button" className="btn btn-secondary" onClick={() => handleExport('pdf')}>
            <Icon name={ICONS.pdf} /> <span>Exporter PDF</span>
          </button>
          <button type="button" className="btn btn-secondary" onClick={() => handleGenerateWorkbook()}>
            <Icon name={ICONS.add} /> <span>G?n?rer Excel</span>
          </button>
        </div>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => {
            setSearch('')
            setCatFilter('Toutes les catégories')
            setStatFilter('Tous les statuts')
            showNotice('success', 'Filtres réinitialisés.')
          }}
        >
          <Icon name={ICONS.reset} /> <span>Réinitialiser</span>
        </button>
      </div>

      <div className="products-filter-card card">
        <div className="filter-row">
          <div className="filter-search">
            <Icon name={ICONS.search} />
            <input
              className="input"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Rechercher par nom, description…"
              aria-label="Rechercher des produits"
            />
          </div>
          <div className="filter-select">
            <label style={{ fontSize: 12, color: 'var(--txt-sec)', marginBottom: 6, display: 'block', fontWeight: 500 }}>Catégorie</label>
            <select
              className="input"
              value={catFilter}
              onChange={(e) => setCatFilter(e.target.value)}
              style={{ height: 40, paddingRight: 24, backgroundImage: "url('data:image/svg+xml;utf8,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%2212%22 height=%2212%22 viewBox=%220 0 12 12%22><path fill=%22%2352627A d=%22M6 8L1.5 3.5l1.4-1.4L6 5.2l3.1-3.1 1.4 1.4z%22/%3E></svg>')", backgroundSize: '12px 12px', backgroundRepeat: 'no-repeat', backgroundPosition: 'right 10px center' }}
            >
              <option value="Toutes les catégories">Toutes les catégories</option>
              {PRODUCT_CATEGORIES.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
          <div className="filter-select">
            <label style={{ fontSize: 12, color: 'var(--txt-sec)', marginBottom: 6, display: 'block', fontWeight: 500 }}>Statut</label>
            <select
              className="input"
              value={statFilter}
              onChange={(e) => setStatFilter(e.target.value)}
              style={{ height: 40, paddingRight: 24, backgroundImage: "url('data:image/svg+xml;utf8,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%2212%22 height=%2212%22 viewBox=%220 0 12 12%22><path fill=%22%2352627A d=%22M6 8L1.5 3.5l1.4-1.4L6 5.2l3.1-3.1 1.4 1.4z%22/%3E></svg>')", backgroundSize: '12px 12px', backgroundRepeat: 'no-repeat', backgroundPosition: 'right 10px center' }}
            >
              <option value="Tous les statuts">Tous les statuts</option>
              {PRODUCT_STATUTS.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              // filters are reactive; button kept for visual parity with original toolbar
            }}
          >
            <Icon name={ICONS.search} /> <span>Filtrer</span>
          </button>
        </div>
      </div>

      <div className="products-stat-cards">
        <StatCard icon={ICONS.produit} label="Total des enregistrements" value={String(stats.total)} accent="var(--accent)" count={stats.actifs} />
        <StatCard icon={ICONS.pdf} label="Montant Total" value={formatMoney(stats.montant)} unit="DH" accent="var(--accent2)" />
        <StatCard icon={ICONS.produit} label="Actifs" value={String(stats.actifs)} accent="var(--success)" count={stats.actifs} />
        <StatCard icon={ICONS.warning} label="Inactifs" value={String(stats.inactifs)} accent="var(--error)" />
      </div>

      <div className="products-table-wrap">
        {filtered.length === 0 ? (
          <div className="products-empty card" style={{ padding: 40, textAlign: 'center' }}>
            <div className="empty-icon" style={{ fontSize: 30 }}>{ICONS.empty}</div>
            <p className="empty-title" style={{ color: 'var(--txt-main)', fontWeight: 700, margin: '10px 0 6px' }}>Aucun produit</p>
            <p className="empty-desc">Commencez par ajouter un produit.</p>
            <button type="button" className="btn btn-primary" style={{ marginTop: 14 }} onClick={() => openForm(null)}>
              <Icon name={ICONS.add} /> <span>+ Ajouter un produit</span>
            </button>
          </div>
        ) : (
          <table className="products-table">
            <thead>
              <tr>
                <th style={{ textAlign: 'center', width: 50 }}></th>
                <th>ID</th>
                <th>Nom</th>
                <th>Catégorie</th>
                <th>Description</th>
                <th>Date</th>
                <th style={{ textAlign: 'right' }}>Montant</th>
                <th style={{ textAlign: 'center' }}>Statut</th>
                <th style={{ textAlign: 'center', width: 90 }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((rec, index) => {
                const s = tone[rec.statut] || tone['Actif']
                return (
                  <tr
                    key={rec.business_id}
                    className={index % 2 ? 'products-row-alt' : undefined}
                    style={{ cursor: 'default' }}
                  >
                    <td style={{ textAlign: 'center', color: 'var(--txt-mut)', fontWeight: 700 }}>
                      {rec.business_id}
                    </td>
                    <td style={{ fontWeight: 700, color: 'var(--txt-main)' }}>{rec.nom}</td>
                    <td style={{ color: 'var(--txt-sec)' }}>{rec.categorie}</td>
                    <td style={{ color: 'var(--txt-mut)', fontStyle: 'italic' }}>{rec.description || '—'}</td>
                    <td style={{ textAlign: 'center', color: 'var(--txt-sec)' }}>{rec.date}</td>
                    <td style={{ textAlign: 'right', fontWeight: 700, color: 'var(--txt-main)' }}>{formatMoney(rec.montant)}</td>
                    <td style={{ textAlign: 'center' }}>
                      <span
                        className="statut-pill"
                        style={{ color: s.color, background: s.bg }}
                      >
                        {rec.statut}
                      </span>
                    </td>
                    <td style={{ textAlign: 'center' }}>
                      <button
                        type="button"
                        className="icon-btn"
                        aria-label="Modifier"
                        onClick={() => openForm(rec)}
                        title="Modifier"
                      >
                        <Icon name={ICONS.edit} style={{ color: 'var(--accent2)', fontSize: 14 }} />
                      </button>
                      <button
                        type="button"
                        className="icon-btn"
                        aria-label="Supprimer"
                        onClick={() => handleDelete(rec)}
                        title="Supprimer"
                        style={{ color: 'var(--error)' }}
                      >
                        <Icon name={ICONS.delete} style={{ fontSize: 14 }} />
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* Add / Edit form modal */}
      {formOpen && (
        <div className="modal-overlay" onClick={closeForm}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title">
                {editing ? 'Modifier Produit' : 'Nouveau Produit'}
              </div>
              <button type="button" className="icon-btn" onClick={closeForm} aria-label="Fermer">
                <Icon name={ICONS.close} style={{ fontSize: 14 }} />
              </button>
            </div>
            <div className="modal-body">
              <p style={{ fontSize: 12, color: 'var(--txt-mut)', margin: '0 0 14px' }}>Les champs marqués * sont obligatoires.</p>

              <div className="field">
                <label>Nom *</label>
                <input
                  ref={nomRef}
                  className="input"
                  value={formNom.current}
                  onChange={(e) => { formNom.current = e.target.value; setFormError('') }}
                  placeholder="Nom"
                  maxLength={255}
                  autoFocus
                />
              </div>

              <div className="field">
                <label>Catégorie</label>
                <select
                  className="input"
                  value={formCat.current}
                  onChange={(e) => { formCat.current = e.target.value; setFormError('') }}
                  style={{ height: 40 }}
                >
                  {PRODUCT_CATEGORIES.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>

              <div className="field">
                <label>Description</label>
                <textarea
                  className="input"
                  value={formDesc.current}
                  onChange={(e) => { formDesc.current = e.target.value; setFormError('') }}
                  placeholder="Description…"
                  rows={3}
                  style={{ height: 90, resize: 'vertical', padding: '8px 12px' }}
                />
              </div>

              <div className="field-row">
                <div className="field">
                  <label>Date *</label>
                  <input
                    className="input"
                    type="date"
                    value={formDate.current}
                    onChange={(e) => { formDate.current = e.target.value; setFormError('') }}
                  />
                </div>
                <div className="field">
                  <label>Montant (DH)</label>
                  <input
                    className="input"
                    value={formMontant.current}
                    onChange={(e) => { formMontant.current = e.target.value; setFormError('') }}
                    placeholder="0.00"
                  />
                </div>
              </div>

              <div className="field">
                <label>Statut</label>
                <select
                  className="input"
                  value={formStatut.current}
                  onChange={(e) => { formStatut.current = e.target.value; setFormError('') }}
                  style={{ height: 40 }}
                >
                  {PRODUCT_STATUTS.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>

              {formError && (
                <div className="form-error" role="alert" style={{ marginTop: 10 }}>
                  {formError.split('\n').map((line, i) => (
                    <div key={i}>{line}</div>
                  ))}
                </div>
              )}

              <div className="modal-footer">
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={formBusy}
                  onClick={() => {
                    const today = new Date().toISOString().slice(0, 10)
                    formNom.current = editing ? editing.nom : ''
                    formCat.current = editing ? editing.categorie : 'Logiciel'
                    formDesc.current = editing ? editing.description : ''
                    formDate.current = editing ? editing.date : today
                    formMontant.current = editing ? formatMoney(editing.montant) : ''
                    formStatut.current = editing ? editing.statut : 'Actif'
                    setFormError('')
                  }}
                >
                  <Icon name={ICONS.reset} /> <span>Réinitialiser</span>
                </button>
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={formBusy}
                  onClick={saveForm}
                >
                  {formBusy ? 'Enregistrement...' : <><Icon name={ICONS.save} /> <span>Enregistrer</span></>}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
