import { useEffect, useMemo, useRef, useState } from 'react'
import { APP_NAME, APP_VERSION } from './app/config'
import * as api from './app/api'
import type { User, Notification } from './app/api'
import Dashboard from './components/Dashboard'
import Clients from './components/Clients'
import Products from './components/Products'
import Stock from './components/Stock'
import Invoices from './components/Invoices'
import Reports from './components/Reports'
import Generer from './components/Generer'
import Studio from './components/Studio'
import Settings from './components/Settings'

type PageKey = 'home' | 'client' | 'produit' | 'stock' | 'facture' | 'rapports' | 'generer' | 'template' | 'settings'

const ICONS: Record<string, string> = {
  home: '\uE80F',
  menu: '\uE700',
  template: '\uE8A5',
  client: '\uE77B',
  produit: '\uE7B8',
  stock: '\uE7B8',
  facture: '\uEA18',
  rapports: '\uE9F9',
  generer: '\uE768',
  settings: '\uE713',
  search: '\uE721',
  bell: '\uEA8F',
  calendar: '\uE787',
  clock: '\uE823',
  chevron: '\uE70D',
  logout: '\uF3B1',
  info: '\uE946',
  close: '\uE711',
  add: '\uE710',
  empty: '\uE7C3',
}

const NAV_GROUPS: Array<{ group: string; items: Array<{ key: PageKey; icon: string; label: string }> }> = [
  {
    group: 'Navigation',
    items: [
      { key: 'home', icon: ICONS.home, label: 'Dashboard' },
      { key: 'client', icon: ICONS.client, label: 'Clients' },
      { key: 'produit', icon: ICONS.produit, label: 'Produits' },
      { key: 'stock', icon: ICONS.stock, label: 'Stock' },
      { key: 'facture', icon: ICONS.facture, label: 'Factures' },
      { key: 'rapports', icon: ICONS.rapports, label: 'Rapports' },
    ],
  },
  {
    group: 'Studio Excel',
    items: [
      { key: 'generer', icon: ICONS.generer, label: 'Générer' },
      { key: 'template', icon: ICONS.template, label: 'Templates' },
    ],
  },
  {
    group: 'Système',
    items: [{ key: 'settings', icon: ICONS.settings, label: 'Paramètres' }],
  },
]

const PAGE_TITLES: Record<PageKey, string> = {
  home: 'Dashboard',
  client: 'Clients',
  produit: 'Produits',
  stock: 'Stock',
  facture: 'Factures',
  rapports: 'Rapports',
  generer: 'Générer',
  template: 'Templates',
  settings: 'Paramètres',
}

const PAGE_SUBTITLES: Record<PageKey, string> = {
  home: 'Gestion commerciale, suivi du stock et création de classeurs Excel professionnels',
  client: 'Manage your contacts and clients',
  produit: 'Manage your product catalogue',
  stock: 'Manage your stock and inventory',
  facture: 'Manage and track your invoices',
  rapports: 'Exports and statistics for your data',
  generer: 'Browse, preview and generate Excel templates',
  template: 'Parcourir la bibliothèque de modèles',
  settings: 'Preferences, data and about',
}

const PAGE_DESCRIPTIONS: Record<PageKey, string> = {
  home: "Gestion commerciale, suivi du stock et création de classeurs Excel professionnels.",
  client: "Gérez vos contacts et clients dans un espace privé et sécurisé.",
  produit: "Gérez votre catalogue produits avec des données propres et isolées par compte.",
  stock: "Suivez votre stock et vos articles avec la même logique métier que l'application originale.",
  facture: "Suivez vos factures et leur statut dans votre espace personnel.",
  rapports: "Consultez les exports et statistiques de vos données.",
  generer: "Parcourez, prévisualisez et générez des modèles Excel.",
  template: "Parcourez la bibliothèque de modèles ExcelDesignerPro.",
  settings: "Gérez les préférences de votre espace ExcelDesignerPro.",
}

function Icon({ name, className, style }: { name: string; className?: string; style?: React.CSSProperties }) {
  return <span className={`icon ${className || ''}`.trim()} style={style} aria-hidden="true">{name}</span>
}

function formatClock(d: Date) {
  const date = d.toLocaleDateString('en-GB', { weekday: 'long', day: '2-digit', month: 'long', year: 'numeric' })
  const time = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  return { date, time }
}

function pageIcon(key: PageKey): string {
  return ICONS[key] || ICONS.template
}

function AuthScreen({ onAuthed }: { onAuthed: (user: User) => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [displayName, setDisplayName] = useState('Admin')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    setSuccess(null)
    setBusy(true)
    try {
      if (mode === 'login') {
        const res = await api.login(email.trim(), password)
        onAuthed(res.user)
      } else {
        const res = await api.register(email.trim(), password, displayName.trim() || 'Admin')
        setSuccess('Compte créé. Connexion en cours...')
        onAuthed(res.user)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Une erreur est survenue.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-wrap">
      <div className="auth-card">
        <div className="auth-brand">
          <div className="brand-mark" aria-hidden="true">
            <div className="sheet">
              <span className="gridline g1" />
              <span className="gridline g2" />
              <span className="gridline g3" />
              <span className="gridv" />
            </div>
          </div>
          <div>
            <div className="brand-name" style={{ fontSize: 20 }}>
              {APP_NAME}<span className="pro">PRO</span>
            </div>
            <div className="auth-sub">Excel template studio — espace sécurisé</div>
          </div>
        </div>

        <h1 className="auth-title">{mode === 'login' ? 'Connexion' : 'Créer un compte'}</h1>
        <p className="auth-sub">
          {mode === 'login'
            ? 'Connectez-vous pour accéder à votre espace ExcelDesignerPro.'
            : 'Inscription gratuite. Vos données restent privées et isolées.'}
        </p>

        <div className="auth-tabs" role="tablist" aria-label="Authentification">
          <button type="button" className={`auth-tab ${mode === 'login' ? 'active' : ''}`} onClick={() => { setMode('login'); setError(null); setSuccess(null) }}>
            Connexion
          </button>
          <button type="button" className={`auth-tab ${mode === 'register' ? 'active' : ''}`} onClick={() => { setMode('register'); setError(null); setSuccess(null) }}>
            Inscription
          </button>
        </div>

        <form onSubmit={submit}>
          {mode === 'register' && (
            <div className="field">
              <label htmlFor="displayName">Nom d'affichage</label>
              <input id="displayName" className="input" value={displayName} onChange={(e) => setDisplayName(e.target.value)} placeholder="Admin" autoComplete="name" maxLength={120} />
            </div>
          )}
          <div className="field">
            <label htmlFor="email">Email</label>
            <input id="email" className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="vous@exemple.com" autoComplete="email" required />
          </div>
          <div className="field">
            <label htmlFor="password">Mot de passe</label>
            <input id="password" className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder={mode === 'register' ? 'Minimum 8 caractères' : 'Votre mot de passe'} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} required minLength={mode === 'register' ? 8 : 1} />
          </div>

          {error && <div className="form-error" role="alert">{error}</div>}
          {success && <div className="form-success">{success}</div>}

          <div style={{ marginTop: 18, display: 'flex', gap: 10 }}>
            <button type="submit" className="btn btn-primary" disabled={busy} style={{ flex: 1, justifyContent: 'center' }}>
              {busy ? 'Veuillez patienter...' : mode === 'login' ? 'Se connecter' : 'Créer mon compte'}
            </button>
          </div>
        </form>

        <div className="auth-footer">
          Application gratuite. Authentification réelle. Données privées par utilisateur.
          <div style={{ marginTop: 6, color: 'var(--txt-mut)' }}>{APP_NAME} <span style={{ color: 'var(--accent-hover)' }}>{APP_VERSION}</span></div>
        </div>
      </div>
    </div>
  )
}

function PageView({ page, user, onSettingsChange }: { page: PageKey; user: User; onSettingsChange?: (s: api.Settings) => void }) {
  const isHome = page === 'home'
  const title = isHome ? 'Tableau de Bord' : PAGE_TITLES[page]

  // The Clients module is a full page layout (toolbar, filters, cards, table);
  // render it directly instead of the generic empty-state shell.
  if (page === 'client') {
    return <Clients user={user} />
  }

  // The Products module is a full page layout (toolbar, filters, cards, table);
  // render it directly instead of the generic empty-state shell.
  if (page === 'produit') {
    return <Products user={user} />
  }

  // The Stock module is a full page layout (toolbar, filters, cards, table);
  // render it directly instead of the generic empty-state shell.
  if (page === 'stock') {
    return <Stock user={user} />
  }

  // The Invoices module is a full page layout (toolbar, filters, cards, table);
  // render it directly instead of the generic empty-state shell.
  if (page === 'facture') {
    return <Invoices user={user} />
  }

  // The Reports module is a full page layout (export center, stats, activity);
  // render it directly instead of the generic empty-state shell.
  if (page === 'rapports') {
    return <Reports user={user} />
  }

  // The Générer module is a full page layout (template gallery, generation panel);
  // render it directly instead of the generic empty-state shell.
  if (page === 'generer') {
    return <Generer user={user} />
  }

  // The Templates Studio is a full page layout (template list + editor);
  // render it directly instead of the generic empty-state shell.
  if (page === 'template') {
    return <Studio user={user} />
  }

  // The Settings page is a full page layout (preferences, data, about).
  if (page === 'settings') {
    return <Settings onSaved={onSettingsChange} />
  }

  return (
    <div>
      <div className="card page-banner">
        <div className="banner-left">
          <div className="banner-icon"><Icon name={pageIcon(page)} /></div>
          <div>
            <h2 className="banner-title">
              {isHome ? (
                <>
                  <span>Tableau de Bord</span>
                  <span className="sep">—</span>
                  <span>ExcelDesigner <span style={{ color: 'var(--accent-hover)' }}>PRO</span></span>
                </>
              ) : title}
            </h2>
            <p className="banner-sub">{PAGE_DESCRIPTIONS[page]}</p>
          </div>
        </div>
        <div className="banner-pills">
          <div className="pill"><span className="dot" />Workspace online</div>
          <div className="pill">{APP_VERSION} • Local data</div>
        </div>
      </div>

      <div className="card">
        <div className="empty-state">
          <div className="empty-icon"><Icon name={isHome ? ICONS.home : pageIcon(page)} style={{ fontSize: 24 }} /></div>
                    <p className="empty-title">{isHome ? `Bienvenue, ${user.display_name}` : PAGE_TITLES[page]}</p>
          <p className="empty-desc">
            {isHome
              ? "Votre espace est prêt. Les indicateurs et modules métier seront connectés aux données réelles dans les phases suivantes, sans données fictives."
              : "Cette section est intégrée au shell fidèle de l'application. Les fonctionnalités métier complètes seront connectées dans les phases suivantes."}
          </p>
        </div>
      </div>
    </div>
  )
}

function MainShell({ user, onLogout, initialPage, settings, onSettingsChange }: { user: User; onLogout: () => Promise<void>; initialPage?: PageKey; settings?: api.Settings | null; onSettingsChange?: (s: api.Settings) => void }) {
  const [page, setPage] = useState<PageKey>(initialPage || 'home')
  const [compact, setCompact] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [search, setSearch] = useState('')
  const [clock, setClock] = useState(() => formatClock(new Date()))
  const [notifOpen, setNotifOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const [logoutBusy, setLogoutBusy] = useState(false)
  const [notice, setNotice] = useState<{ kind: 'error' | 'success'; text: string } | null>(null)
  const profileRef = useRef<HTMLDivElement | null>(null)
  const notifRef = useRef<HTMLDivElement | null>(null)

  // Notifications state
  const [notifications, setNotifications] = useState<Notification[]>([])
  const [notifLoading, setNotifLoading] = useState(false)
  const unreadCount = notifications.filter(n => !n.is_read).length

  useEffect(() => {
    const t = window.setInterval(() => setClock(formatClock(new Date())), 1000)
    return () => window.clearInterval(t)
  }, [])

  useEffect(() => {
    function onDoc(e: MouseEvent) {
      const target = e.target as Node
      if (profileRef.current && !profileRef.current.contains(target)) setProfileOpen(false)
      if (notifRef.current && !notifRef.current.contains(target)) setNotifOpen(false)
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') { setProfileOpen(false); setNotifOpen(false); setMobileOpen(false) }
    }
    document.addEventListener('mousedown', onDoc)
    document.addEventListener('keydown', onKey)
    return () => { document.removeEventListener('mousedown', onDoc); document.removeEventListener('keydown', onKey) }
  }, [])

  useEffect(() => { setNotice(null) }, [page])

  async function loadNotifications() {
    setNotifLoading(true)
    try {
      const data = await api.getNotifications(50)
      setNotifications(data)
    } catch (err) {
      console.error('Failed to load notifications', err)
    } finally {
      setNotifLoading(false)
    }
  }

  useEffect(() => {
    loadNotifications()
  }, [])

  async function handleMarkRead(id: number) {
    try {
      await api.markNotificationRead(id)
      setNotifications(prev => prev.map(n => n.id === id ? { ...n, is_read: true } : n))
    } catch (err) {
      console.error('Failed to mark notification as read', err)
    }
  }

  async function handleMarkAllRead() {
    try {
      await api.markAllNotificationsRead()
      setNotifications(prev => prev.map(n => ({ ...n, is_read: true })))
    } catch (err) {
      console.error('Failed to mark all notifications as read', err)
    }
  }

  async function handleDeleteNotification(id: number) {
    try {
      await api.deleteNotification(id)
      setNotifications(prev => prev.filter(n => n.id !== id))
    } catch (err) {
      console.error('Failed to delete notification', err)
    }
  }

  function goToNotification(n: Notification) {
    setNotifOpen(false)
    if (n.related_entity_type && n.related_entity_id) {
      const pageMap: Record<string, PageKey> = {
        client: 'client',
        produit: 'produit',
        stock: 'stock',
        facture: 'facture',
        template: 'template',
      }
      const key = pageMap[n.related_entity_type]
      if (key) go(key)
    }
  }

  const filteredGroups = useMemo(() => {
    const q = search.trim().toLowerCase()
    if (!q) return NAV_GROUPS
    return NAV_GROUPS.map((g) => ({
      ...g,
      items: g.items.filter((it) => it.label.toLowerCase().includes(q) || it.key.toLowerCase().includes(q)),
    })).filter((g) => g.items.length > 0)
  }, [search])

  function go(next: PageKey) {
    setPage(next)
    setMobileOpen(false)
    setNotifOpen(false)
    setProfileOpen(false)
    // Match the desktop behaviour: last_mode changes on every page change.
    // The backend applies it in-session and only persists it when remember=true.
    if (settings && next !== page) {
      api.updateSettings({ last_mode: next }).catch(() => { /* non-fatal */ })
    }
  }

  function onSearchSubmit(e: React.FormEvent) {
    e.preventDefault()
    const q = search.trim().toLowerCase()
    if (!q) return
    const all = NAV_GROUPS.flatMap((g) => g.items)
    const match = all.find((it) => it.label.toLowerCase().includes(q) || it.key.toLowerCase().includes(q))
    if (match) go(match.key)
    else { setPage('generer'); setMobileOpen(false) }
  }

  async function handleLogout() {
    setLogoutBusy(true)
    setNotice(null)
    try {
      await onLogout()
    } catch (err) {
      setNotice({ kind: 'error', text: err instanceof Error ? err.message : 'Déconnexion impossible.' })
      setLogoutBusy(false)
    }
  }

  return (
    <div className="app-shell">
      {mobileOpen && <div className="mobile-scrim" onClick={() => setMobileOpen(false)} aria-hidden="true" />}
      <aside className={`sidebar ${compact ? 'compact' : ''} ${mobileOpen ? 'mobile-open' : ''}`}>
        <div className="sidebar-brand">
          <div className="brand-mark" aria-hidden="true">
            <div className="sheet">
              <span className="gridline g1" />
              <span className="gridline g2" />
              <span className="gridline g3" />
              <span className="gridv" />
            </div>
          </div>
          <div className="brand-text">
            <div className="brand-name">{APP_NAME}<span className="pro">PRO</span></div>
            <div className="brand-sub">Excel template studio</div>
          </div>
        </div>

        <nav className="sidebar-nav" aria-label="Navigation principale">
          {filteredGroups.map((group) => (
            <div className="nav-group" key={group.group}>
              <div className="nav-group-label">{group.group}</div>
              {group.items.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  className={`nav-item ${page === item.key ? 'active' : ''}`}
                  onClick={() => go(item.key)}
                  title={item.label}
                >
                  <Icon name={item.icon} className="nav-icon" />
                  <span className="nav-label">{item.label}</span>
                </button>
              ))}
            </div>
          ))}
          {filteredGroups.length === 0 && (
            <div style={{ padding: '16px 10px', color: 'var(--txt-mut)', fontSize: 12 }}>Aucun résultat.</div>
          )}
        </nav>

        <div className="sidebar-bottom">
          <div className="workspace-card">
            <div className="workspace-online">
              <span className="online-dot">●</span>
              <span>Workspace online</span>
            </div>
            <div className="workspace-meta">{APP_VERSION}  •  Local data</div>
          </div>
        </div>
      </aside>

      <div className="main-wrap">
        <header className="header">
          <div className="header-left">
            <button
              type="button"
              className="menu-btn"
              aria-label="Afficher/masquer le menu"
              onClick={() => {
                if (window.innerWidth <= 720) setMobileOpen((v) => !v)
                else setCompact((v) => !v)
              }}
            >
              <Icon name={ICONS.menu} />
            </button>
            <div className="page-titles">
              <h1 className="page-title">{PAGE_TITLES[page]}</h1>
              <p className="page-subtitle">{PAGE_SUBTITLES[page]}</p>
            </div>
          </div>

          <div className="header-right">
            <form className="header-search" onSubmit={onSearchSubmit} role="search">
              <Icon name={ICONS.search} />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search templates..."
                aria-label="Search templates"
              />
            </form>

            <div style={{ position: 'relative' }} ref={notifRef}>
              <button
                type="button"
                className="icon-btn"
                aria-label="Notifications"
                onClick={() => { setNotifOpen((v) => !v); setProfileOpen(false) }}
              >
                <Icon name={ICONS.bell} style={{ fontSize: 16 }} />
                {unreadCount > 0 && (
                  <span className="notif-badge">{unreadCount}</span>
                )}
              </button>
              {notifOpen && (
                <div className="dropdown" role="menu" aria-label="Notifications" style={{ width: 340 }}>
                  <div className="dropdown-head">
                    <span className="dropdown-title">Notifications</span>
                    <span className="dropdown-meta">{notifications.length} activité(s)</span>
                  </div>
                  {notifLoading ? (
                    <div className="dropdown-empty" style={{ padding: 20 }}>
                      <span className="icon" style={{ fontSize: 24 }}>⏳</span>
                      <p>Chargement…</p>
                    </div>
                  ) : notifications.length === 0 ? (
                    <div className="dropdown-empty">
                      <Icon name={ICONS.empty} style={{ fontSize: 24 }} />
                      <p>Aucune notification</p>
                    </div>
                  ) : (
                    <>
                      {notifications.map((n) => (
                        <button
                          key={n.id}
                          type="button"
                          className={`notif-item ${n.is_read ? 'notif-item-read' : 'notif-item-unread'}`}
                          onClick={() => {
                            handleMarkRead(n.id)
                            goToNotification(n)
                          }}
                        >
                          <div className="notif-content">
                            <div className="notif-title">{n.title}</div>
                            <div className="notif-message">{n.message}</div>
                            <div className="notif-meta">
                              <span className={`notif-type notif-type-${n.type}`}>{n.type}</span>
                              {n.created_at && <span className="notif-time">{new Date(n.created_at).toLocaleString('fr-FR', { weekday: 'short', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })}</span>}
                            </div>
                          </div>
                          <div className="notif-actions">
                            {!n.is_read && (
                              <button type="button" className="icon-btn" onClick={(e) => { e.stopPropagation(); handleMarkRead(n.id) }} title="Marquer comme lu">
                                <Icon name={ICONS.check} style={{ fontSize: 12 }} />
                              </button>
                            )}
                            <button type="button" className="icon-btn" onClick={(e) => { e.stopPropagation(); handleDeleteNotification(n.id) }} title="Supprimer">
                              <Icon name={ICONS.delete} style={{ fontSize: 12 }} />
                            </button>
                          </div>
                        </button>
                      ))}
                      <div className="dropdown-foot" style={{ padding: '8px 14px', borderTop: '1px solid var(--border-input)' }}>
                        <button
                          type="button"
                          className="dropdown-foot-btn"
                          onClick={() => { handleMarkAllRead(); setNotifOpen(false) }}
                        >
                          Tout marquer comme lu
                        </button>
                        <button
                          type="button"
                          className="dropdown-foot-btn"
                          onClick={() => { go('home'); setNotifOpen(false) }}
                        >
                          Ouvrir le journal d'activité
                        </button>
                      </div>
                    </>
                  )}
                </div>
              )}
            </div>

            <div className="clock" aria-label="Horloge">
              <div className="clock-date"><Icon name={ICONS.calendar} /><span>{clock.date}</span></div>
              <div className="clock-time"><Icon name={ICONS.clock} /><span>{clock.time}</span></div>
            </div>

            <div className="header-divider" />

            <div style={{ position: 'relative' }} ref={profileRef}>
              <button type="button" className="profile" onClick={() => { setProfileOpen((v) => !v); setNotifOpen(false) }} aria-haspopup="menu" aria-expanded={profileOpen}>
                <div className="avatar">
                  {(user.display_name || 'A').trim().charAt(0).toUpperCase() || 'A'}
                  <span className="presence" />
                </div>
                <div className="profile-meta">
                  <span className="profile-name">{user.display_name || 'Admin'}</span>
                  <span className="profile-role">Administrator</span>
                </div>
                <Icon name={ICONS.chevron} className="profile-chevron" />
              </button>
              {profileOpen && (
                <div className="dropdown" style={{ width: 220 }} role="menu" aria-label="Menu utilisateur">
                  <button type="button" className="menu-item" onClick={() => go('settings')}>
                    <Icon name={ICONS.settings} />
                    <span>Paramètres</span>
                  </button>
                  <div className="menu-sep" />
                  <button type="button" className="menu-item" onClick={handleLogout} disabled={logoutBusy}>
                    <Icon name={ICONS.logout} />
                    <span>{logoutBusy ? 'Déconnexion...' : 'Déconnexion'}</span>
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="content">
          {notice && (
            <div className={notice.kind === 'error' ? 'form-error' : 'form-success'} style={{ marginBottom: 16 }} role="status">
              {notice.text}
            </div>
          )}
          {page === 'home' ? <Dashboard onNavigate={go} /> : <PageView page={page} user={user} onSettingsChange={onSettingsChange} />}
        </main>
      </div>
    </div>
  )
}

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)
  const [bootError, setBootError] = useState<string | null>(null)
  const [startPage, setStartPage] = useState<PageKey>('home')
  const [settings, setSettings] = useState<api.Settings | null>(null)

  const VALID_PAGES: PageKey[] = [
    'home', 'client', 'produit', 'stock', 'facture', 'rapports', 'generer', 'template', 'settings',
  ]

  useEffect(() => {
    let active = true
    ;(async () => {
      try {
        const me = await api.getMe()
        if (!active) return
        setUser(me)
      } catch {
        if (active) setUser(null)
      }
      // Honor the remembered page/mode setting on session restore.
      try {
        const s = await api.getSettings()
        if (active) {
          setSettings(s)
          const mode = s.last_mode as PageKey
          if (mode && VALID_PAGES.includes(mode)) {
            setStartPage(mode)
          }
        }
      } catch { /* settings non-fatal: open home */ }
      if (active) setLoading(false)
    })()
    return () => { active = false }
  }, [])

  async function handleLogout() {
    await api.logout()
    setUser(null)
  }

  if (loading) {
    return (
      <div className="loading-screen">
        <div className="loading-card">
          <div className="spinner" />
          <div style={{ color: 'var(--txt-main)', fontWeight: 700, marginBottom: 6 }}>{APP_NAME}</div>
          <div className="muted">Chargement de la session...</div>
        </div>
      </div>
    )
  }

  if (bootError) {
    return (
      <div className="loading-screen">
        <div className="card" style={{ maxWidth: 520, padding: 24 }}>
          <p className="empty-title">Erreur de chargement</p>
          <p className="empty-desc" style={{ marginBottom: 16 }}>{bootError}</p>
          <button className="btn btn-primary" onClick={() => window.location.reload()}>Réessayer</button>
        </div>
      </div>
    )
  }

  if (!user) {
    return <AuthScreen onAuthed={(u) => { setBootError(null); setUser(u) }} />
  }

  return <MainShell user={user} onLogout={handleLogout} initialPage={startPage} settings={settings} onSettingsChange={setSettings} />
}
