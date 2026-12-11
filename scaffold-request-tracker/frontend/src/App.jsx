import { useCallback, useEffect, useState } from 'react'
import { api } from './api.js'
import RequestsView from './views/RequestsView.jsx'
import RequestDrawer from './views/RequestDrawer.jsx'
import MapView from './views/MapView.jsx'
import MaterialsView from './views/MaterialsView.jsx'
import Dashboard from './views/Dashboard.jsx'
import ImportExport from './views/ImportExport.jsx'
import Settings from './views/Settings.jsx'

const TABS = ['Requests', 'Map', 'Materials', 'Dashboard', 'Import/Export', 'Settings']
const POLL_MS = 30000

export default function App() {
  const [tab, setTab] = useState('Requests')
  const [schema, setSchema] = useState(null)
  const [me, setMe] = useState(null)
  const [requests, setRequests] = useState([])
  const [openId, setOpenId] = useState(null)
  const [banner, setBanner] = useState(null)
  const [tick, setTick] = useState(0)
  const [loaded, setLoaded] = useState(false)

  const notify = useCallback((message, kind = 'error') => setBanner({ message, kind }), [])

  const loadSchema = useCallback(() => api('/schema').then(setSchema).catch((e) => notify(e.message)), [notify])
  const loadRequests = useCallback(
    () => api('/requests').then((r) => { setRequests(r); setLoaded(true) }).catch((e) => notify(e.message)),
    [notify])

  useEffect(() => { loadSchema(); api('/me').then(setMe).catch((e) => notify(e.message)) }, [loadSchema, notify])
  useEffect(() => { loadRequests() }, [loadRequests, tick])
  useEffect(() => {
    const t = setInterval(() => { if (!document.hidden) setTick((x) => x + 1) }, POLL_MS)
    const vis = () => { if (!document.hidden) setTick((x) => x + 1) }
    document.addEventListener('visibilitychange', vis)
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', vis) }
  }, [])
  useEffect(() => { if (banner?.kind === 'ok') { const t = setTimeout(() => setBanner(null), 4000); return () => clearTimeout(t) } }, [banner])

  const refresh = () => { loadRequests(); setTick((x) => x + 1) }
  const openReq = openId && openId !== 'new' ? requests.find((r) => r.request_id === openId) : null
  const common = { schema, requests, onOpen: setOpenId, notify, tick, refresh }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">Scaffold Request Tracker</div>
        <nav>{TABS.map((t) => <button key={t} className={t === tab ? 'on' : ''} onClick={() => setTab(t)}>{t}</button>)}</nav>
        <div className="who" title="Signed in as">{me?.email}</div>
      </header>
      {banner && <div className={'banner ' + banner.kind}>{banner.message}<button onClick={() => setBanner(null)} aria-label="Dismiss">x</button></div>}
      <main>
        {!schema || !loaded ? <p className="muted pad">Loading...</p> : (
          <>
            {tab === 'Requests' && <RequestsView {...common} />}
            {tab === 'Map' && <MapView {...common} />}
            {tab === 'Materials' && <MaterialsView {...common} />}
            {tab === 'Dashboard' && <Dashboard {...common} />}
            {tab === 'Import/Export' && <ImportExport {...common} reloadSchema={loadSchema} />}
            {tab === 'Settings' && <Settings {...common} me={me} reloadSchema={loadSchema} />}
          </>
        )}
      </main>
      {openId && schema && (
        <RequestDrawer key={openId} id={openId} schema={schema} listVersion={openReq?.version}
          onClose={() => setOpenId(null)} onOpen={setOpenId} onChanged={refresh} notify={notify} />
      )}
    </div>
  )
}
