import { useEffect, useMemo, useState } from 'react';
import { apiDelete, apiGet, apiPatch, apiPost, checkHealth, clearSession, readSession, rows, saveSession } from './api.js';

const ROLE_LABEL = { CLIENTE: 'Cliente', PROFESIONAL: 'Profesional', ADMINISTRADOR: 'Administración' };
const STATUS_LABEL = { CONFIRMADA: 'Confirmada', PENDIENTE: 'Pendiente', COMPLETADA: 'Completada', CANCELADA: 'Cancelada', NO_ASISTIO: 'No asistió' };
const DAY_NAMES = ['Domingo', 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado'];
const money = (value) => new Intl.NumberFormat('es-CL', { style: 'currency', currency: 'CLP', maximumFractionDigits: 0 }).format(Number(value || 0));
const todayChile = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Santiago', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
const dateTime = (value) => value ? new Intl.DateTimeFormat('es-CL', { timeZone: 'America/Santiago', weekday: 'short', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false }).format(new Date(value)) : '—';
const userRole = (user) => Number(user?.id_rol) === 1 ? 'ADMINISTRADOR' : Number(user?.id_rol) === 2 ? 'PROFESIONAL' : (user?.rol || 'CLIENTE').toUpperCase();
const appointmentId = (item) => item.id_cita ?? item.id;
const titleName = (user) => `${user?.nombre || ''} ${user?.apellido || ''}`.trim() || 'Usuario';

function App() {
  const [session, setSession] = useState(readSession);
  const [route, setRoute] = useState(() => window.location.hash.replace(/^#\/?/, ''));
  const [expired, setExpired] = useState(false);

  useEffect(() => {
    const onHash = () => setRoute(window.location.hash.replace(/^#\/?/, ''));
    const onExpired = () => { setSession(null); setExpired(true); setRoute(''); };
    window.addEventListener('hashchange', onHash);
    window.addEventListener('agendapp:session-expired', onExpired);
    return () => {
      window.removeEventListener('hashchange', onHash);
      window.removeEventListener('agendapp:session-expired', onExpired);
    };
  }, []);

  const pathReset = window.location.pathname.endsWith('/recuperar_clave.html');
  if (pathReset || route === 'recuperar') return <ResetView />;
  if (!session?.usuario) return <LoginView onLogin={(value) => { saveSession(value); setSession(value); setExpired(false); }} expired={expired} />;

  const role = userRole(session.usuario);
  const props = { user: session.usuario, onLogout: () => { clearSession(); setSession(null); setRoute(''); window.location.hash = ''; } };
  if (role === 'ADMINISTRADOR') return <AdminView {...props} route={route} />;
  if (role === 'PROFESIONAL') return <ProfessionalView {...props} />;
  return <ClientView {...props} route={route} />;
}

function LoginView({ onLogin, expired }) {
  const [role, setRole] = useState('CLIENTE');
  const [mode, setMode] = useState('login');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(expired ? { type: 'warning', text: 'Tu sesión venció. Vuelve a ingresar.' } : null);

  async function submitLogin(event) {
    event.preventDefault(); setBusy(true); setMessage(null);
    const form = new FormData(event.currentTarget);
    try {
      const data = await apiPost('/auth/login/', { correo: form.get('correo'), clave: form.get('password') });
      const actual = userRole(data.usuario);
      if (actual !== role) {
        setMessage({ type: 'error', text: `Esta cuenta corresponde al portal ${ROLE_LABEL[actual] || actual}. Elige ese perfil para continuar.` });
        return;
      }
      onLogin(data);
    } catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }

  async function submitRegister(event) {
    event.preventDefault(); setBusy(true); setMessage(null);
    const form = new FormData(event.currentTarget);
    if (form.get('password') !== form.get('confirm')) {
      setMessage({ type: 'error', text: 'Las contraseñas no coinciden.' }); setBusy(false); return;
    }
    try {
      await apiPost('/auth/register/', {
        nombre: form.get('nombre'), apellido: form.get('apellido'), correo: form.get('correo'),
        telefono: form.get('telefono'), password: form.get('password'),
      });
      setMode('login'); setRole('CLIENTE');
      setMessage({ type: 'success', text: 'Cuenta creada. Ya puedes iniciar sesión con tu correo y contraseña.' });
    } catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }

  const roleTabs = [['CLIENTE', 'Cliente'], ['PROFESIONAL', 'Profesional'], ['ADMINISTRADOR', 'Administrador']];
  return (
    <main className="auth-layout">
      <div className="auth-orbit orbit-one" /><div className="auth-orbit orbit-two" />
      <section className="auth-card">
        <BrandMark />
        <p className="eyebrow center">AGENDA INTELIGENTE · ATENCIÓN PERSONAL</p>
        <h1>{mode === 'register' ? 'Tu próxima cita, más simple.' : 'Todo tu tiempo, en orden.'}</h1>
        <p className="auth-copy">{mode === 'register' ? 'Crea una cuenta de cliente para reservar y seguir tus citas.' : 'Entra a tu espacio para reservar, atender o administrar.'}</p>
        {mode === 'login' && <div className="role-tabs" role="tablist" aria-label="Tipo de cuenta">
          {roleTabs.map(([value, label]) => <button key={value} type="button" role="tab" aria-selected={role === value} className={role === value ? 'active' : ''} onClick={() => { setRole(value); setMessage(null); }}>{label}</button>)}
        </div>}
        {mode === 'register' ? <form className="form-stack" onSubmit={submitRegister} onInput={() => setMessage(null)}>
          <div className="form-row"><Field label="Nombre" name="nombre" required autoComplete="given-name" /><Field label="Apellido" name="apellido" required autoComplete="family-name" /></div>
          <Field label="Correo electrónico" name="correo" type="email" required autoComplete="email" />
          <Field label="Teléfono" name="telefono" type="tel" autoComplete="tel" />
          <Field label="Contraseña" name="password" type="password" required minLength="8" autoComplete="new-password" />
          <Field label="Repetir contraseña" name="confirm" type="password" required minLength="8" autoComplete="new-password" />
          <Feedback message={message} />
          <button className="button button-primary full" disabled={busy}>{busy ? 'Creando cuenta…' : 'Crear cuenta de cliente'} <span aria-hidden="true">↗</span></button>
          <button className="text-button" type="button" onClick={() => { setMode('login'); setMessage(null); }}>Ya tengo una cuenta</button>
        </form> : <form className="form-stack" onSubmit={submitLogin} onInput={() => setMessage(null)}>
          <Field label="Correo electrónico" name="correo" type="email" required autoComplete="username" placeholder="nombre@correo.cl" />
          <Field label="Contraseña" name="password" type="password" required autoComplete="current-password" placeholder="Tu contraseña" />
          <div className="form-meta"><button className="text-button" type="button" onClick={() => { window.location.hash = '#/recuperar'; }}>¿Olvidaste tu contraseña?</button></div>
          <Feedback message={message} />
          <button className="button button-primary full" disabled={busy}>{busy ? 'Ingresando…' : 'Entrar a AgendApp'} <span aria-hidden="true">↗</span></button>
          <p className="auth-foot">¿Primera vez aquí? <button type="button" className="text-button inline" onClick={() => { setMode('register'); setRole('CLIENTE'); setMessage(null); }}>Crear cuenta gratis</button></p>
        </form>}
        <p className="auth-legal">Acceso protegido por perfil. Tu información se usa para gestionar tu agenda.</p>
      </section>
      <div className="auth-side-note"><span className="live-dot" /> AGENDA EN UN SOLO LUGAR <span>·</span> AGENDAPP</div>
    </main>
  );
}

function ResetView() {
  const token = new URLSearchParams(window.location.search).get('token') || '';
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(false);
  const [requestUrl, setRequestUrl] = useState('');
  const [sent, setSent] = useState(false);

  async function requestReset(event) {
    event.preventDefault(); setBusy(true); setMessage(null);
    try {
      const form = new FormData(event.currentTarget);
      const data = await apiPost('/auth/password-reset/request/', { correo: form.get('correo'), origen: 'react' });
      let recoveryUrl = data.debug_reset_url || '';
      if (recoveryUrl && ['localhost', '127.0.0.1'].includes(window.location.hostname)) {
        try {
          const issued = new URL(recoveryUrl);
          const tokenValue = issued.searchParams.get('token');
          if (tokenValue) {
            const localReactUrl = new URL('/recuperar_clave.html', window.location.origin);
            localReactUrl.searchParams.set('token', tokenValue);
            localReactUrl.searchParams.set('origen', 'react');
            recoveryUrl = localReactUrl.toString();
          }
        } catch { /* Si el servidor entregó una URL no estándar, se muestra como vino. */ }
      }
      setRequestUrl(recoveryUrl); setSent(true);
      setMessage({ type: 'success', text: data.mensaje || 'Si la cuenta existe, recibirás un enlace de recuperación.' });
    } catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }

  async function confirmReset(event) {
    event.preventDefault(); setBusy(true); setMessage(null);
    const form = new FormData(event.currentTarget);
    if (form.get('password') !== form.get('confirm')) { setMessage({ type: 'error', text: 'Las contraseñas no coinciden.' }); setBusy(false); return; }
    try {
      const data = await apiPost('/auth/password-reset/confirm/', { token, nueva_clave: form.get('password'), confirmar_clave: form.get('confirm') });
      setMessage({ type: 'success', text: data.mensaje || 'Contraseña actualizada.' });
      window.setTimeout(() => { window.location.href = '/'; }, 1500);
    } catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }

  return <main className="auth-layout"><div className="auth-orbit orbit-one" />
    <section className="auth-card compact"><BrandMark />
      <p className="eyebrow center">RECUPERACIÓN SEGURA</p>
      <h1>{token ? 'Crea una nueva clave.' : 'Vuelve a entrar.'}</h1>
      <p className="auth-copy">{token ? 'El enlace tiene vigencia limitada. Elige una contraseña que recuerdes.' : 'Ingresa tu correo registrado y te enviaremos un enlace para restablecerla.'}</p>
      {token ? <form className="form-stack" onSubmit={confirmReset} onInput={() => setMessage(null)}>
        <Field label="Nueva contraseña" name="password" type="password" required minLength="8" autoComplete="new-password" />
        <Field label="Repetir contraseña" name="confirm" type="password" required minLength="8" autoComplete="new-password" />
        <Feedback message={message} />
        <button className="button button-primary full" disabled={busy}>{busy ? 'Guardando…' : 'Guardar contraseña'}</button>
      </form> : <form className="form-stack" onSubmit={requestReset} onInput={() => setMessage(null)}>
        <Field label="Correo electrónico" name="correo" type="email" required autoComplete="email" placeholder="nombre@correo.cl" />
        <Feedback message={message} />
        {requestUrl && <a className="debug-link" href={requestUrl}>Abrir enlace local de recuperación</a>}
        <button className="button button-primary full" disabled={busy}>{busy ? 'Enviando…' : sent ? 'Enviar otro enlace' : 'Enviar enlace de recuperación'}</button>
      </form>}
      <a href="/" className="text-button back-link">← Volver a iniciar sesión</a>
    </section>
    <div className="auth-side-note"><span className="live-dot" /> PRIVACIDAD Y ACCESO SEGURO · AGENDAPP</div>
  </main>;
}

function BrandMark() { return <div className="brand-mark"><span className="brand-symbol">A</span><span>Agend<span>App</span></span></div>; }
function Field({ label, id, name, type = 'text', ...props }) {
  const fieldId = id || name;
  return <label className="field" htmlFor={fieldId}><span>{label}</span><input id={fieldId} name={name} type={type} {...props} /></label>;
}
function Feedback({ message }) { return message ? <div className={`feedback ${message.type}`} role="status" aria-live="polite">{message.text}</div> : null; }
function StatusPill({ value }) { const key = (value || 'PENDIENTE').toUpperCase(); return <span className={`status-pill status-${key}`}>{STATUS_LABEL[key] || key.replaceAll('_', ' ')}</span>; }
function SectionTitle({ kicker, title, subtitle, action }) { return <div className="section-title"><div><p className="eyebrow">{kicker}</p><h2>{title}</h2>{subtitle && <p className="muted">{subtitle}</p>}</div>{action}</div>; }
function MetricCard({ label, value, note, accent = '' }) { return <div className={`metric-card ${accent}`}><span className="metric-label">{label}</span><strong>{value}</strong>{note && <span className="metric-note">{note}</span>}</div>; }
function EmptyState({ title, text }) { return <div className="empty-state"><span className="empty-mark">✳</span><strong>{title}</strong><span>{text}</span></div>; }

function PageFrame({ user, role, title, subtitle, menu, active, onLogout, children }) {
  const [sound, setSound] = useState(() => localStorage.getItem('agendapp_sound') === 'on');
  const [mobileMenu, setMobileMenu] = useState(false);
  const [apiStatus, setApiStatus] = useState('checking');
  useEffect(() => {
    let active = true;
    async function ping() {
      const online = await checkHealth();
      if (active) setApiStatus(online ? 'online' : 'offline');
    }
    ping();
    const interval = setInterval(ping, 30000);
    return () => { active = false; clearInterval(interval); };
  }, []);
  function toggleSound() {
    const next = !sound; setSound(next); localStorage.setItem('agendapp_sound', next ? 'on' : 'off');
    if (next && window.AudioContext) {
      const context = new window.AudioContext(); const oscillator = context.createOscillator(); const gain = context.createGain();
      oscillator.type = 'sine'; oscillator.frequency.value = 660; gain.gain.value = 0.025;
      oscillator.connect(gain); gain.connect(context.destination); oscillator.start(); oscillator.stop(context.currentTime + 0.09);
      oscillator.onended = () => context.close();
    }
  }
  return <div className="app-shell">
    <aside className={`sidebar ${mobileMenu ? 'open' : ''}`}>
      <BrandMark />
      <div className="workspace-label">ESPACIO DE TRABAJO</div>
      <div className="profile-chip"><span className="avatar">{(user.nombre || 'A').slice(0, 1).toUpperCase()}</span><span><strong>{titleName(user)}</strong><small>{ROLE_LABEL[role] || role}</small></span><span className="profile-live" /></div>
      <nav className="side-nav" aria-label="Navegación principal">
        {menu.map(([key, label, symbol]) => <button key={key} className={active === key ? 'selected' : ''} onClick={() => { window.location.hash = `#/${key}`; setMobileMenu(false); }}><span className="nav-symbol">{symbol}</span>{label}<span className="nav-arrow">›</span></button>)}
      </nav>
      <div className="sidebar-spacer" />
      <div className={`sidebar-status api-status ${apiStatus}`}>
        <span className="live-dot" />
        {apiStatus === 'checking' ? 'Verificando API…' : apiStatus === 'online' ? 'API conectada' : 'API sin conexión'}
      </div>
      <button className="logout-button" onClick={onLogout}><span>↪</span> Cerrar sesión</button>
    </aside>
    <main className="main-area">
      <header className="topbar">
        <button className="mobile-menu-button" aria-label="Abrir navegación" onClick={() => setMobileMenu(!mobileMenu)}>☰</button>
        <div><span className="breadcrumb">AGENDAPP <span>/</span> {ROLE_LABEL[role]?.toUpperCase()}</span><div className="topbar-title">{title}</div></div>
        <div className="topbar-actions"><span className="date-chip">{new Intl.DateTimeFormat('es-CL', { timeZone: 'America/Santiago', weekday: 'long', day: '2-digit', month: 'long' }).format(new Date())}</span><button className={`sound-button ${sound ? 'on' : ''}`} onClick={toggleSound} aria-label={sound ? 'Desactivar sonido' : 'Activar sonido'} title="Tonos de interfaz opcionales">{sound ? '♫ Sonido' : '♩ Silencio'}</button></div>
      </header>
      <div className="page-content"><div className="page-heading"><div><p className="eyebrow">{subtitle}</p><h1>{title}</h1></div><span className="today-status"><span className="live-dot" /> Agenda activa</span></div>{children}</div>
      <footer className="app-footer"><span>AGENDAPP <b>·</b> SISTEMA DE GESTIÓN DE CITAS</span><span>INTERFAZ FRONTEND · REACT</span></footer>
    </main>
  </div>;
}

function ClientView({ user, onLogout, route }) {
  const [appointments, setAppointments] = useState([]);
  const [branches, setBranches] = useState([]);
  const [services, setServices] = useState([]);
  const [professionals, setProfessionals] = useState([]);
  const [branch, setBranch] = useState(''); const [service, setService] = useState(''); const [professional, setProfessional] = useState('');
  const [date, setDate] = useState(todayChile); const [slots, setSlots] = useState([]); const [bookingStep, setBookingStep] = useState(1); const [selectedSlot, setSelectedSlot] = useState(null);
  const [appointmentsTab, setAppointmentsTab] = useState('upcoming');
  const [loading, setLoading] = useState(true); const [busy, setBusy] = useState(false); const [message, setMessage] = useState(null);

  async function loadAppointments() {
    const data = await apiGet('/reservas/citas/'); setAppointments(rows(data));
  }
  useEffect(() => {
    Promise.all([apiGet('/catalogos/sucursales/'), loadAppointments()])
      .then(([data]) => setBranches(rows(data).filter((item) => item.activo !== false)))
      .catch((error) => setMessage({ type: 'error', text: error.message }))
      .finally(() => setLoading(false));
  }, []);
  useEffect(() => {
    setService(''); setProfessional(''); setSlots([]);
    if (!branch) { setServices([]); setProfessionals([]); return; }
    Promise.all([apiGet(`/catalogos/servicios/?sucursal=${branch}`), apiGet(`/personal/profesionales/?sucursal=${branch}`)])
      .then(([s, p]) => { setServices(rows(s)); setProfessionals(rows(p)); })
      .catch((error) => setMessage({ type: 'error', text: error.message }));
  }, [branch]);
  useEffect(() => {
    setProfessional(''); setSlots([]);
    if (!service || !branch) return;
    apiGet(`/personal/profesionales/?sucursal=${branch}&servicio=${service}`)
      .then((data) => setProfessionals(rows(data)))
      .catch((error) => setMessage({ type: 'error', text: error.message }));
  }, [service, branch]);
  useEffect(() => {
    if (route === 'reserva') document.getElementById('booking-section')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, [route]);

  async function searchSlots() {
    if (!branch || !service || !professional || !date) { setMessage({ type: 'warning', text: 'Elige sucursal, servicio, profesional y fecha para consultar.' }); return; }
    setBusy(true); setMessage(null); setSlots([]);
    try { const data = await apiGet(`/reservas/disponibilidad/?profesional=${professional}&servicio=${service}&fecha=${date}`); setSlots(data.slots || data.slots_disponibles || []); if (!(data.slots || data.slots_disponibles || []).length) setMessage({ type: 'info', text: data.mensaje || 'No hay horarios disponibles para esa fecha.' }); }
    catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }
  async function book() {
    if (!selectedSlot) return;
    setBusy(true); setMessage(null);
    try {
      await apiPost('/reservas/citas/', { id_sucursal: Number(branch), id_profesional: Number(professional), id_servicio: Number(service), fecha_hora_inicio: selectedSlot.datetime_inicio });
      setSlots([]); setSelectedSlot(null); setBookingStep(1); setMessage({ type: 'success', text: 'Cita reservada y confirmada. La lista ya está actualizada.' }); await loadAppointments();
    } catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }
  async function cancel(item) {
    if (!window.confirm('¿Cancelar esta cita?')) return;
    setBusy(true); setMessage(null);
    try { await apiPost(`/reservas/citas/${appointmentId(item)}/cancelar/`, {}); await loadAppointments(); setMessage({ type: 'success', text: 'La cita se canceló correctamente.' }); }
    catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }
  const upcoming = useMemo(() => appointments.filter((item) => ['PENDIENTE', 'CONFIRMADA'].includes(item.estado) && new Date(item.fecha_hora_inicio) >= new Date()).sort((a, b) => new Date(a.fecha_hora_inicio) - new Date(b.fecha_hora_inicio)), [appointments]);
  const history = useMemo(() => appointments.filter((item) => !(['PENDIENTE', 'CONFIRMADA'].includes(item.estado) && new Date(item.fecha_hora_inicio) >= new Date())).sort((a, b) => new Date(b.fecha_hora_inicio) - new Date(a.fecha_hora_inicio)), [appointments]);
  const visibleAppointments = appointmentsTab === 'upcoming' ? upcoming : history;

  const bookingSteps = ['Sucursal', 'Servicio', 'Profesional', 'Horario', 'Confirmación'];
  const canAdvance = [Boolean(branch), Boolean(service), Boolean(professional), Boolean(selectedSlot)];
  return <PageFrame user={user} role="CLIENTE" title="Mi agenda" subtitle="TU ESPACIO PERSONAL" active={route === 'reserva' ? 'reserva' : 'cliente'} onLogout={onLogout} menu={[["cliente", "Mi agenda", "◷"], ["reserva", "Reservar una cita", "+"]]}>
    <SectionTitle kicker="NUEVA RESERVA" title="Encuentra tu próximo horario" subtitle="Selecciona el lugar y servicio; los horarios se consultan en tiempo real." />
    <section id="booking-section" className="panel booking-panel">
      <div className="booking-progress" aria-label={`Paso ${bookingStep} de 5`}>
        {bookingSteps.map((label, index) => { const step = index + 1; return <button type="button" key={label} className={`${bookingStep === step ? 'current' : ''} ${bookingStep > step ? 'done' : ''}`} aria-current={bookingStep === step ? 'step' : undefined} onClick={() => step < bookingStep && setBookingStep(step)} disabled={step >= bookingStep}><span>{bookingStep > step ? '✓' : `0${step}`}</span><small>{label}</small></button>; })}
      </div>
      <div className="booking-step"><span>0{bookingStep}</span><div><strong>{bookingSteps[bookingStep - 1]}</strong><small>{bookingStep === 1 ? 'Elige dónde quieres atenderte.' : bookingStep === 2 ? 'Selecciona qué atención necesitas.' : bookingStep === 3 ? 'Escoge quién realizará el servicio.' : bookingStep === 4 ? 'Consulta la agenda y selecciona una hora.' : 'Revisa los datos antes de confirmar.'}</small></div></div>
      {bookingStep === 1 && <div className="booking-fields single-field"><SelectField label="Sucursal" value={branch} onChange={(value) => { setBranch(value); setSelectedSlot(null); setSlots([]); }} options={branches.map((item) => [item.id_sucursal, item.nombre])} placeholder="Selecciona sucursal" /></div>}
      {bookingStep === 2 && <div className="booking-fields single-field"><SelectField label="Servicio" value={service} onChange={(value) => { setService(value); setMessage(null); setSelectedSlot(null); }} options={services.map((item) => [item.id_servicio, `${item.nombre} · ${money(item.precio)}`])} placeholder="Selecciona servicio" disabled={!branch} /></div>}
      {bookingStep === 3 && <div className="booking-fields single-field"><SelectField label="Profesional" value={professional} onChange={(value) => { setProfessional(value); setSelectedSlot(null); setSlots([]); }} options={professionals.map((item) => [item.id_profesional, item.nombre_completo || item.nombre || `Profesional ${item.id_profesional}`])} placeholder="Selecciona profesional" disabled={!service} /></div>}
      {bookingStep === 4 && <div className="booking-fields date-slot-step"><Field label="Fecha de atención" name="booking-date" type="date" min={todayChile()} value={date} onChange={(event) => { setDate(event.target.value); setSlots([]); setSelectedSlot(null); }} /><button className="button button-primary" onClick={searchSlots} disabled={busy}>{busy ? 'Consultando…' : 'Consultar horarios'} <span>↗</span></button></div>}
      {bookingStep === 5 && <div className="booking-summary"><div><span>SUCURSAL</span><strong>{branches.find((item) => String(item.id_sucursal) === branch)?.nombre || '—'}</strong></div><div><span>SERVICIO</span><strong>{services.find((item) => String(item.id_servicio) === service)?.nombre || '—'}</strong><small>{money(services.find((item) => String(item.id_servicio) === service)?.precio)}</small></div><div><span>PROFESIONAL</span><strong>{professionals.find((item) => String(item.id_profesional) === professional)?.nombre_completo || '—'}</strong></div><div><span>FECHA Y HORA</span><strong>{new Intl.DateTimeFormat('es-CL', { timeZone: 'America/Santiago', weekday: 'long', day: '2-digit', month: 'long' }).format(new Date(`${date}T12:00:00`))} · {selectedSlot?.hora_inicio}</strong></div></div>}
      {slots.length > 0 && bookingStep === 4 && <div className="slot-results"><div className="slot-heading"><div><p className="eyebrow">HORARIOS DISPONIBLES</p><strong>{slots.length} opciones para el {new Intl.DateTimeFormat('es-CL', { timeZone: 'America/Santiago', day: '2-digit', month: 'long' }).format(new Date(`${date}T12:00:00`))}</strong></div><span>Hora de Chile continental</span></div><div className="slot-grid">{slots.map((slot) => <button className="slot-button" key={slot.datetime_inicio} onClick={() => { setSelectedSlot(slot); setBookingStep(5); setMessage(null); }} disabled={busy}><span>{slot.hora_inicio}</span><small>Elegir esta hora</small></button>)}</div></div>}
      <div className="booking-footer"><span className="quiet-note">{bookingStep < 5 ? `Paso ${bookingStep} de 5 · ${bookingSteps[bookingStep - 1]}` : 'La reserva queda sujeta a confirmación del servidor.'}</span><div className="booking-actions">{bookingStep > 1 && <button className="button button-quiet" onClick={() => { setMessage(null); setBookingStep(bookingStep - 1); }}>← Atrás</button>}{bookingStep < 4 && <button className="button button-primary" onClick={() => { setMessage(null); setBookingStep(bookingStep + 1); }} disabled={!canAdvance[bookingStep - 1]}>Continuar <span>↗</span></button>}{bookingStep === 5 && <button className="button button-primary" onClick={book} disabled={busy}>{busy ? 'Confirmando…' : 'Confirmar reserva'} <span>✓</span></button>}</div></div>
      <Feedback message={message} />
    </section>
    <SectionTitle kicker="TUS RESERVAS" title={appointmentsTab === 'upcoming' ? 'Citas próximas' : 'Historial de citas'} subtitle={appointmentsTab === 'upcoming' ? 'Aquí puedes revisar o cancelar tus horas activas.' : 'Consulta las atenciones completadas, canceladas o pasadas.'} action={<div className="appointment-tools"><div className="client-list-tabs" role="tablist" aria-label="Mis citas"><button role="tab" aria-selected={appointmentsTab === 'upcoming'} className={appointmentsTab === 'upcoming' ? 'active' : ''} onClick={() => setAppointmentsTab('upcoming')}>Próximas</button><button role="tab" aria-selected={appointmentsTab === 'history'} className={appointmentsTab === 'history' ? 'active' : ''} onClick={() => setAppointmentsTab('history')}>Historial</button></div><button className="button button-quiet" onClick={() => loadAppointments()} disabled={loading}>↻ Actualizar</button></div>} />
    <section className="panel table-panel"><div className="table-scroll"><table><thead><tr><th>FECHA Y HORA</th><th>SERVICIO</th><th>PROFESIONAL</th><th>SUCURSAL</th><th>ESTADO</th><th></th></tr></thead><tbody>
      {loading ? <tr><td colSpan="6" className="table-message">Cargando tus citas…</td></tr> : visibleAppointments.length ? visibleAppointments.map((item) => <tr key={appointmentId(item)}><td><strong>{dateTime(item.fecha_hora_inicio)}</strong></td><td>{item.servicio_nombre || `Servicio #${item.id_servicio}`}</td><td>{item.profesional_nombre || '—'}</td><td>{item.sucursal_nombre || '—'}</td><td><StatusPill value={item.estado} /></td><td>{appointmentsTab === 'upcoming' && ['PENDIENTE', 'CONFIRMADA'].includes(item.estado) && <button className="button button-danger small" onClick={() => cancel(item)} disabled={busy}>Cancelar</button>}</td></tr>) : <tr><td colSpan="6"><EmptyState title={appointmentsTab === 'upcoming' ? 'No hay citas próximas' : 'Tu historial está vacío'} text={appointmentsTab === 'upcoming' ? 'Elige un servicio arriba para reservar tu próxima hora.' : 'Cuando completes o canceles una cita, aparecerá aquí.'} /></td></tr>}
    </tbody></table></div></section>
  </PageFrame>;
}

function SelectField({ label, value, onChange, options, placeholder, disabled = false, name }) {
  return <label className="field" htmlFor={name || `select-${label.toLowerCase().replaceAll(' ', '-')}`}><span>{label}</span><select id={name || `select-${label.toLowerCase().replaceAll(' ', '-')}`} value={value} onChange={(event) => onChange(event.target.value)} disabled={disabled}><option value="">{placeholder || 'Seleccionar'}</option>{options.map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select></label>;
}
function FormSelectField({ label, name, options, defaultValue = '', placeholder = 'Seleccionar', onChange, required = true }) {
  return <label className="field" htmlFor={name}><span>{label}</span><select id={name} name={name} defaultValue={defaultValue} onChange={onChange} required={required}><option value="">{placeholder}</option>{options.map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select></label>;
}

function ProfessionalView({ user, onLogout }) {
  const [date, setDate] = useState(todayChile); const [appointments, setAppointments] = useState([]); const [loading, setLoading] = useState(true); const [message, setMessage] = useState(null); const [busyId, setBusyId] = useState('');
  async function load() {
    setLoading(true); setMessage(null);
    try { const data = await apiGet(`/reservas/citas/?fecha=${date}`); setAppointments(rows(data)); }
    catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setLoading(false); }
  }
  useEffect(() => { load(); }, [date]);
  async function setStatus(item, status) {
    setBusyId(appointmentId(item)); setMessage(null);
    try {
      if (status === 'CANCELADA') await apiPost(`/reservas/citas/${appointmentId(item)}/cancelar/`, {});
      else if (status === 'COMPLETADA') await apiPost(`/reservas/citas/${appointmentId(item)}/completar/`, {});
      else await apiPatch(`/reservas/citas/${appointmentId(item)}/`, { estado: status });
      await load(); setMessage({ type: 'success', text: `Cita actualizada: ${STATUS_LABEL[status] || status}.` });
    } catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusyId(''); }
  }
  const counts = appointments.reduce((acc, item) => { acc[item.estado] = (acc[item.estado] || 0) + 1; return acc; }, {});
  return <PageFrame user={user} role="PROFESIONAL" title="Agenda de atención" subtitle="OPERACIÓN DIARIA" active="profesional" onLogout={onLogout} menu={[["profesional", "Agenda diaria", "◷"]]}>
    <SectionTitle kicker="AGENDA DEL DÍA" title="Organiza cada atención" subtitle="Filtra por fecha y actualiza el estado de tus citas desde aquí." action={<label className="date-filter"><span>FECHA</span><input type="date" value={date} onChange={(event) => setDate(event.target.value)} /></label>} />
    <div className="metrics-grid three"><MetricCard label="Citas del día" value={appointments.length} note="Reservas visibles para tu perfil" /><MetricCard label="Por atender" value={(counts.CONFIRMADA || 0) + (counts.PENDIENTE || 0)} note="Pendientes y confirmadas" accent="metric-green" /><MetricCard label="Completadas" value={counts.COMPLETADA || 0} note="Atenciones finalizadas" accent="metric-lime" /></div>
    <SectionTitle kicker="LISTADO" title={new Intl.DateTimeFormat('es-CL', { timeZone: 'America/Santiago', weekday: 'long', day: '2-digit', month: 'long' }).format(new Date(`${date}T12:00:00`))} subtitle="Solo muestra las citas asignadas a tu cuenta profesional." />
    <section className="panel table-panel"><Feedback message={message} /><div className="table-scroll"><table><thead><tr><th>HORA</th><th>CLIENTE</th><th>SERVICIO</th><th>SUCURSAL</th><th>ESTADO</th><th>ACCIONES</th></tr></thead><tbody>
      {loading ? <tr><td colSpan="6" className="table-message">Cargando la agenda…</td></tr> : appointments.length ? appointments.map((item) => <tr key={appointmentId(item)}><td><strong>{new Intl.DateTimeFormat('es-CL', { timeZone: 'America/Santiago', hour: '2-digit', minute: '2-digit', hour12: false }).format(new Date(item.fecha_hora_inicio))}</strong></td><td>{item.cliente_nombre || `Cliente #${item.id_cliente}`}</td><td>{item.servicio_nombre || '—'}</td><td>{item.sucursal_nombre || '—'}</td><td><StatusPill value={item.estado} /></td><td className="actions-cell">{['CONFIRMADA', 'PENDIENTE'].includes(item.estado) && <><button className="button button-primary small" onClick={() => setStatus(item, 'COMPLETADA')} disabled={busyId === appointmentId(item)}>Finalizar</button><button className="button button-quiet small" onClick={() => setStatus(item, 'NO_ASISTIO')} disabled={busyId === appointmentId(item)}>No asistió</button></>}</td></tr>) : <tr><td colSpan="6"><EmptyState title="Agenda despejada" text="No hay citas para la fecha seleccionada." /></td></tr>}
    </tbody></table></div></section>
  </PageFrame>;
}

function AdminView({ user, onLogout, route }) {
  const [tab, setTab] = useState('resumen'); const [from, setFrom] = useState(todayChile); const [to, setTo] = useState(todayChile);
  const [metrics, setMetrics] = useState(null); const [appointments, setAppointments] = useState([]); const [services, setServices] = useState([]); const [branches, setBranches] = useState([]); const [professionals, setProfessionals] = useState([]);
  const [loading, setLoading] = useState(true); const [message, setMessage] = useState(null); const [modal, setModal] = useState(''); const [selected, setSelected] = useState(null); const [busy, setBusy] = useState(false);
  const [newProfessionalBranch, setNewProfessionalBranch] = useState('');
  const invalidDateRange = Boolean(from && to && from > to);
  const dateRangeWarning = 'La fecha de inicio no puede ser posterior a la fecha de término.';

  async function loadBase() {
    setLoading(true); setMessage(null);
    const outcomes = await Promise.allSettled([
      apiGet('/catalogos/sucursales/'), apiGet('/catalogos/servicios/'), apiGet('/personal/profesionales/'), apiGet('/reservas/citas/'),
    ]);
    if (outcomes[0].status === 'fulfilled') setBranches(rows(outcomes[0].value));
    if (outcomes[1].status === 'fulfilled') setServices(rows(outcomes[1].value));
    if (outcomes[2].status === 'fulfilled') setProfessionals(rows(outcomes[2].value));
    if (outcomes[3].status === 'fulfilled') setAppointments(rows(outcomes[3].value));
    const error = outcomes.find((result) => result.status === 'rejected');
    if (error) setMessage({ type: 'error', text: `Una sección no pudo cargarse: ${error.reason.message}` });
    setLoading(false);
  }
  async function loadMetrics() {
    if (invalidDateRange) {
      setMetrics(null);
      setMessage({ type: 'warning', text: dateRangeWarning });
      return;
    }
    try {
      const params = new URLSearchParams(); if (from) params.set('desde', from); if (to) params.set('hasta', to);
      setMetrics(await apiGet(`/reservas/metricas/?${params.toString()}`));
      setMessage((current) => current?.type === 'warning' ? null : current);
    } catch (error) { setMessage({ type: 'error', text: error.message }); }
  }
  useEffect(() => { loadBase(); }, []);
  useEffect(() => { if (tab === 'resumen') loadMetrics(); }, [tab, from, to]);
  useEffect(() => { if (['resumen', 'citas', 'servicios', 'equipo'].includes(route)) setTab(route); }, [route]);
  useEffect(() => {
    if (invalidDateRange) setMessage({ type: 'warning', text: dateRangeWarning });
    else setMessage((current) => current?.text === dateRangeWarning ? null : current);
  }, [invalidDateRange]);
  const activeServices = services.filter((item) => item.activo !== false);
  const activeProfessionals = professionals.filter((item) => !['INACTIVO', 'INACTIVE'].includes((item.estado_laboral || '').toUpperCase()));
  const filteredAppointments = (invalidDateRange ? [] : appointments).filter((item) => {
    const date = item.fecha_hora_inicio?.slice(0, 10); return (!from || date >= from) && (!to || date <= to);
  });

  async function changeAppointment(item, status) {
    setBusy(true); setMessage(null);
    try {
      if (status === 'CANCELADA') await apiPost(`/reservas/citas/${appointmentId(item)}/cancelar/`, {});
      else if (status === 'COMPLETADA') await apiPost(`/reservas/citas/${appointmentId(item)}/completar/`, {});
      else await apiPatch(`/reservas/citas/${appointmentId(item)}/`, { estado: status });
      await loadBase(); setMessage({ type: 'success', text: 'Estado de la cita actualizado.' });
    } catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }
  async function saveService(event) {
    event.preventDefault(); setBusy(true); setMessage(null);
    const form = new FormData(event.currentTarget); const id = selected?.id_servicio;
    const payload = { id_sucursal: Number(form.get('id_sucursal')), nombre: form.get('nombre'), descripcion: form.get('descripcion'), precio: form.get('precio'), duracion_minutos: Number(form.get('duracion_minutos')), activo: id ? form.get('activo') === 'true' : true };
    try { if (id) await apiPatch(`/catalogos/servicios/${id}/`, payload); else await apiPost('/catalogos/servicios/', payload); setModal(''); await loadBase(); setMessage({ type: 'success', text: id ? 'Servicio actualizado.' : 'Servicio creado.' }); }
    catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }
  async function toggleService(item) {
    setBusy(true); setMessage(null);
    try { await apiPatch(`/catalogos/servicios/${item.id_servicio}/`, { activo: item.activo === false }); await loadBase(); setMessage({ type: 'success', text: 'Estado del servicio actualizado.' }); }
    catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }
  async function saveProfessional(event) {
    event.preventDefault();
    if (busy) return;
    setBusy(true); setMessage(null);
    const form = new FormData(event.currentTarget);
    const editing = Boolean(selected?.id_profesional);
    const payload = editing
      ? { nombre: form.get('nombre'), apellido: form.get('apellido'), correo_nuevo: form.get('correo'), telefono_nuevo: form.get('telefono'), especialidad: form.get('especialidad'), porcentaje_comision: form.get('porcentaje_comision') }
      : { id_sucursal: Number(form.get('id_sucursal')), nombre: form.get('nombre'), apellido: form.get('apellido'), correo_nuevo: form.get('correo'), telefono_nuevo: form.get('telefono'), password: form.get('password'), especialidad: form.get('especialidad'), porcentaje_comision: form.get('porcentaje_comision'), estado_laboral: 'ACTIVO' };
    if (editing && form.get('password')) payload.password = form.get('password');
    const start = form.get('hora_inicio'); const end = form.get('hora_fin'); const day = form.get('dia_semana');
    if (!editing && (start || end || day) && !(start && end && day)) {
      setMessage({ type: 'error', text: 'Para guardar el primer horario debes indicar día, hora de inicio y término.' }); setBusy(false); return;
    }
    try {
      if (editing) {
        await apiPatch(`/personal/profesionales/${selected.id_profesional}/`, payload);
        setModal('');
        await loadBase();
        setMessage({ type: 'success', text: 'Perfil profesional actualizado.' });
        return;
      }

      const created = await apiPost('/personal/profesionales/', payload);
      // El profesional ya quedó creado. Cerramos el modal de inmediato para
      // que un fallo en los pasos opcionales no parezca una creación fallida.
      setModal('');

      const warnings = [];
      const serviceIds = form.getAll('servicios').map(Number).filter(Boolean);
      if (serviceIds.length) {
        try {
          await apiPost(`/personal/profesionales/${created.id_profesional}/asignar_servicios/`, { servicios_ids: serviceIds });
        } catch (error) {
          warnings.push(`los servicios (${error.message})`);
        }
      }
      if (start && end && day) {
        try {
          await apiPost('/personal/horarios/', { id_profesional: created.id_profesional, dia_semana: Number(day), hora_inicio: start, hora_fin: end });
        } catch (error) {
          warnings.push(`el horario (${error.message})`);
        }
      }

      await loadBase();
      setMessage(warnings.length
        ? { type: 'warning', text: `Profesional creado, pero no se pudieron guardar ${warnings.join(' y ')}. Puedes completarlo desde su tarjeta.` }
        : { type: 'success', text: 'Profesional creado con sus servicios y horario indicado.' });
    } catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }
  async function updateProfessional(item, status) {
    setBusy(true); setMessage(null);
    try { await apiPatch(`/personal/profesionales/${item.id_profesional}/`, { estado_laboral: status }); await loadBase(); setMessage({ type: 'success', text: 'Estado del profesional actualizado.' }); }
    catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }
  async function deleteProfessional(item) {
    if (!window.confirm(`¿Dar de baja a ${item.nombre_completo || 'este profesional'}? La baja es lógica y conserva sus citas históricas.`)) return;
    setBusy(true); setMessage(null);
    try { await apiDelete(`/personal/profesionales/${item.id_profesional}/`); await loadBase(); setMessage({ type: 'success', text: 'Profesional dado de baja; el historial se conservó.' }); }
    catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }
  async function assignServices(event) {
    event.preventDefault(); setBusy(true); setMessage(null);
    const serviceIds = [...event.currentTarget.querySelectorAll('input[name="servicios"]:checked')].map((input) => Number(input.value));
    try { await apiPost(`/personal/profesionales/${selected.id_profesional}/asignar_servicios/`, { servicios_ids: serviceIds }); setModal(''); await loadBase(); setMessage({ type: 'success', text: 'Servicios del profesional actualizados.' }); }
    catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }
  async function addSchedule(event) {
    event.preventDefault(); setBusy(true); setMessage(null);
    const form = new FormData(event.currentTarget);
    try { await apiPost('/personal/horarios/', { id_profesional: selected.id_profesional, dia_semana: Number(form.get('dia_semana')), hora_inicio: form.get('hora_inicio'), hora_fin: form.get('hora_fin') }); setModal(''); await loadBase(); setMessage({ type: 'success', text: 'Horario agregado.' }); }
    catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }
  async function deleteSchedule(id) {
    if (!window.confirm('¿Quitar este horario?')) return;
    setBusy(true); setMessage(null);
    try { await apiDelete(`/personal/horarios/${id}/`); await loadBase(); setMessage({ type: 'success', text: 'Horario eliminado.' }); }
    catch (error) { setMessage({ type: 'error', text: error.message }); }
    finally { setBusy(false); }
  }

  const menu = [['resumen', 'Resumen', '⌂'], ['citas', 'Agenda y citas', '◷'], ['servicios', 'Servicios', '◇'], ['equipo', 'Equipo y horarios', '♧']];
  return <PageFrame user={user} role="ADMINISTRADOR" title="Centro de operaciones" subtitle="PANEL DE CONTROL" active={tab} onLogout={onLogout} menu={menu}>
    <div className="admin-toolbar"><div className="admin-tabs" role="tablist" aria-label="Secciones del panel">{menu.map(([key, label]) => <button role="tab" aria-selected={tab === key} className={tab === key ? 'active' : ''} onClick={() => setTab(key)} key={key}>{label}</button>)}</div><button className="button button-quiet" onClick={loadBase} disabled={loading}>↻ Sincronizar</button></div>
    <Feedback message={message} />
    {tab === 'resumen' && <>
      <SectionTitle kicker="LECTURA RÁPIDA" title="Así se mueve tu operación" subtitle="Las métricas se calculan con las citas del periodo seleccionado." action={<div className="range-filter"><label><span>DESDE</span><input type="date" value={from} max={to || undefined} onChange={(event) => setFrom(event.target.value)} /></label><label><span>HASTA</span><input type="date" value={to} min={from || undefined} onChange={(event) => setTo(event.target.value)} /></label></div>} />
      <div className="metrics-grid four"><MetricCard label="Citas del periodo" value={metrics?.total_citas ?? '—'} note="Incluye todos los estados" /><MetricCard label="Ingresos estimados" value={money(metrics?.ingresos_estimados)} note="Pendientes y confirmadas" accent="metric-green" /><MetricCard label="Tasa de asistencia" value={metrics?.tasa_asistencia == null ? '—' : `${metrics.tasa_asistencia}%`} note="Completadas / observadas" accent="metric-lime" /><MetricCard label="Servicios activos" value={activeServices.length} note="Disponibles para reservar" /></div>
      <div className="admin-overview-grid"><section className="panel"><SectionTitle kicker="POR ESTADO" title="Citas en el periodo" />{metrics?.estados ? <div className="state-breakdown">{Object.entries(metrics.estados).map(([status, count]) => <div key={status}><span><StatusPill value={status} /></span><strong>{count}</strong><div className="meter"><i style={{ width: `${Math.min(100, (count / Math.max(metrics.total_citas || 1, 1)) * 100)}%` }} /></div></div>)}</div> : <EmptyState title="Sin métricas disponibles" text="Revisa la conexión y vuelve a sincronizar." />}</section>
        <section className="panel"><SectionTitle kicker="EQUIPO" title="Profesionales activos" /><div className="quick-list">{activeProfessionals.slice(0, 6).map((item) => <div className="quick-row" key={item.id_profesional}><span className="avatar small-avatar">{(item.nombre_completo || 'P').slice(0, 1)}</span><span><strong>{item.nombre_completo || `Profesional ${item.id_profesional}`}</strong><small>{item.especialidad || 'Atención general'}</small></span><span className="mini-count">{item.horarios?.length || 0} turnos</span></div>)}{!activeProfessionals.length && <EmptyState title="Equipo sin registros" text="Agrega profesionales en Equipo y horarios." />}</div></section></div>
    </>}
    {tab === 'citas' && <><SectionTitle kicker="AGENDA Y ASISTENCIA" title="Gestiona las reservas" subtitle="Filtra el listado por un intervalo y registra cada resultado." action={<div className="range-filter"><label><span>DESDE</span><input type="date" value={from} max={to || undefined} onChange={(event) => setFrom(event.target.value)} /></label><label><span>HASTA</span><input type="date" value={to} min={from || undefined} onChange={(event) => setTo(event.target.value)} /></label></div>} /><DataTable loading={loading} rows={filteredAppointments} columns={['FECHA Y HORA', 'CLIENTE', 'SERVICIO', 'PROFESIONAL', 'ESTADO', 'ACCIONES']} emptyTitle="Sin citas en este rango" emptyText="Prueba con otras fechas o sincroniza el panel." render={(item) => <><td><strong>{dateTime(item.fecha_hora_inicio)}</strong></td><td>{item.cliente_nombre || '—'}</td><td>{item.servicio_nombre || '—'}</td><td>{item.profesional_nombre || '—'}</td><td><StatusPill value={item.estado} /></td><td className="actions-cell">{['PENDIENTE', 'CONFIRMADA'].includes(item.estado) && <><button className="button button-primary small" disabled={busy} onClick={() => changeAppointment(item, 'COMPLETADA')}>Finalizar</button><button className="button button-quiet small" disabled={busy} onClick={() => changeAppointment(item, 'NO_ASISTIO')}>No asistió</button><button className="button button-danger small" disabled={busy} onClick={() => changeAppointment(item, 'CANCELADA')}>Cancelar</button></>}</td></>} /></>}
    {tab === 'servicios' && <><SectionTitle kicker="CATÁLOGO" title="Servicios por sucursal" subtitle="Activa, pausa o ajusta precio y duración de cada servicio." action={<button className="button button-primary" onClick={() => { setSelected(null); setMessage(null); setModal('servicio'); }}>＋ Nuevo servicio</button>} /><DataTable loading={loading} rows={services} columns={['SERVICIO', 'SUCURSAL', 'DURACIÓN', 'PRECIO', 'ESTADO', 'ACCIONES']} emptyTitle="Catálogo vacío" emptyText="Crea el primer servicio del catálogo." render={(item) => <><td><strong>{item.nombre}</strong><small className="cell-subtitle">{item.descripcion || 'Sin descripción'}</small></td><td>{item.nombre_sucursal || branches.find((row) => row.id_sucursal === item.id_sucursal)?.nombre || '—'}</td><td>{item.duracion_minutos} min</td><td>{money(item.precio)}</td><td><span className={`status-pill ${item.activo === false ? 'status-CANCELADA' : 'status-COMPLETADA'}`}>{item.activo === false ? 'Inactivo' : 'Activo'}</span></td><td className="actions-cell"><button className="button button-quiet small" onClick={() => { setSelected(item); setMessage(null); setModal('servicio'); }}>Editar</button><button className="button button-quiet small" disabled={busy} onClick={() => toggleService(item)}>{item.activo === false ? 'Activar' : 'Pausar'}</button></td></>} /></>}
    {tab === 'equipo' && <><SectionTitle kicker="PERSONAL Y DISPONIBILIDAD" title="Equipo y horarios" subtitle="Administra profesionales, servicios habilitados y turnos de atención." action={<button className="button button-primary" onClick={() => { setSelected(null); setNewProfessionalBranch(''); setMessage(null); setModal('profesional'); }}>＋ Agregar profesional</button>} />
      <div className="team-grid">{professionals.map((item) => <article className="team-card" key={item.id_profesional}><div className="team-card-head"><span className="avatar">{(item.nombre_completo || 'P').slice(0, 1)}</span><div><strong>{item.nombre_completo || `Profesional ${item.id_profesional}`}</strong><small>{item.especialidad || 'Atención general'} · {item.nombre_sucursal || 'Sucursal'}</small></div><span className={`team-status ${(item.estado_laboral || '').toUpperCase() === 'ACTIVO' ? 'active' : ''}`}>{item.estado_laboral || 'ACTIVO'}</span></div>
        <div className="team-services"><span>SERVICIOS</span><div className="tag-list">{(item.servicios || []).length ? item.servicios.map((service) => <span key={service.id_servicio}>{service.nombre}</span>) : <small>Sin servicios asignados</small>}</div></div>
        <div className="team-hours"><span>HORARIOS</span>{(item.horarios || []).length ? item.horarios.map((hour) => <div className="hour-row" key={hour.id_horario}><span>{hour.nombre_dia || DAY_NAMES[hour.dia_semana]}</span><strong>{String(hour.hora_inicio).slice(0, 5)}–{String(hour.hora_fin).slice(0, 5)}</strong><button className="icon-button" title="Quitar horario" onClick={() => deleteSchedule(hour.id_horario)} disabled={busy}>×</button></div>) : <small>Sin horarios cargados</small>}</div>
        <div className="team-actions"><button className="button button-quiet small" onClick={() => { setSelected(item); setMessage(null); setModal('profesional'); }}>Editar perfil</button><button className="button button-quiet small" onClick={() => { setSelected(item); setMessage(null); setModal('asignar'); }}>Servicios</button><button className="button button-quiet small" onClick={() => { setSelected(item); setMessage(null); setModal('horario'); }}>＋ Horario</button><button className="button button-quiet small" disabled={busy} onClick={() => updateProfessional(item, (item.estado_laboral || '').toUpperCase() === 'ACTIVO' ? 'INACTIVO' : 'ACTIVO')}>{(item.estado_laboral || '').toUpperCase() === 'ACTIVO' ? 'Desactivar' : 'Activar'}</button><button className="button button-danger small" disabled={busy} onClick={() => deleteProfessional(item)}>Dar de baja</button></div>
      </article>)}{!professionals.length && !loading && <div className="panel"><EmptyState title="Aún no hay profesionales" text="Agrega al equipo para habilitar reservas." /></div>}</div>
      <p className="quiet-note page-note">Tu cuenta administra solo las sucursales asignadas.</p>
    </>}
    {modal === 'servicio' && <Modal title={selected?.id_servicio ? 'Editar servicio' : 'Nuevo servicio'} onClose={() => setModal('')}><form className="form-stack" onSubmit={saveService}>
      <Feedback message={message} />
      <FormSelectField name="id_sucursal" label="Sucursal" defaultValue={selected?.id_sucursal || ''} options={branches.filter((item) => item.activo !== false).map((item) => [item.id_sucursal, item.nombre])} placeholder="Selecciona sucursal" />
      <Field label="Nombre del servicio" name="nombre" required defaultValue={selected?.nombre || ''} />
      <Field label="Descripción" name="descripcion" defaultValue={selected?.descripcion || ''} />
      <div className="form-row"><Field label="Precio (CLP)" name="precio" type="number" min="0" step="1" required defaultValue={selected?.precio ?? ''} /><Field label="Duración en minutos" name="duracion_minutos" type="number" min="5" step="5" required defaultValue={selected?.duracion_minutos || 30} /></div>
      {selected && <label className="field"><span>Disponibilidad</span><select name="activo" defaultValue={selected.activo === false ? 'false' : 'true'}><option value="true">Activo</option><option value="false">Pausado</option></select></label>}
      <ModalActions onCancel={() => setModal('')} busy={busy} label="Guardar servicio" />
    </form></Modal>}
    {modal === 'profesional' && <Modal title={selected ? 'Editar profesional' : 'Agregar profesional'} onClose={() => setModal('')}><form className="form-stack" onSubmit={saveProfessional}>
      <Feedback message={message} />
      <div className="form-row"><Field label="Nombre" name="nombre" required defaultValue={selected?.nombre_completo?.split(' ')[0] || ''} /><Field label="Apellido" name="apellido" required defaultValue={selected?.nombre_completo?.split(' ').slice(1).join(' ') || ''} /></div>
      <Field label="Correo" name="correo" type="email" required defaultValue={selected?.correo || ''} /><Field label="Teléfono" name="telefono" type="tel" defaultValue={selected?.telefono || ''} />
      <Field label={selected ? 'Cambiar contraseña (opcional)' : 'Contraseña inicial'} name="password" type="password" minLength="8" required={!selected} />
      {selected ? <p className="quiet-note">Sucursal: {selected.nombre_sucursal || 'Asignada por el sistema'}</p> : <FormSelectField name="id_sucursal" label="Sucursal" defaultValue={newProfessionalBranch} onChange={(event) => setNewProfessionalBranch(event.target.value)} options={branches.filter((item) => item.activo !== false).map((item) => [item.id_sucursal, item.nombre])} placeholder="Selecciona sucursal" />}
      <div className="form-row"><Field label="Especialidad" name="especialidad" required defaultValue={selected?.especialidad || ''} /><Field label="Comisión (%)" name="porcentaje_comision" type="number" min="0" max="100" step="0.5" defaultValue={selected?.porcentaje_comision || '0'} /></div>
      {!selected && <><fieldset className="check-field"><legend>Servicios que atenderá</legend><div className="check-grid">{services.filter((item) => item.activo !== false && String(item.id_sucursal) === newProfessionalBranch).map((item) => <label key={item.id_servicio}><input type="checkbox" name="servicios" value={item.id_servicio} /> {item.nombre}</label>)}{!newProfessionalBranch && <small>Selecciona la sucursal para ver sus servicios.</small>}</div></fieldset>
      <fieldset className="check-field"><legend>Primer horario (opcional)</legend><div className="form-row"><FormSelectField name="dia_semana" label="Día" required={false} options={DAY_NAMES.map((day, index) => [index, day])} placeholder="Selecciona día" /><Field label="Desde" name="hora_inicio" type="time" /><Field label="Hasta" name="hora_fin" type="time" /></div><p className="quiet-note">La pausa fija de almuerzo de 12:00 a 13:00 no admite reservas.</p></fieldset></>}
      <ModalActions onCancel={() => setModal('')} busy={busy} label={selected ? 'Guardar cambios' : 'Crear profesional'} />
    </form></Modal>}
    {modal === 'asignar' && selected && <Modal title={`Servicios · ${selected.nombre_completo || 'Profesional'}`} onClose={() => setModal('')}><form className="form-stack" onSubmit={assignServices}><Feedback message={message} /><fieldset className="check-field"><legend>Servicios habilitados</legend><div className="check-grid">{services.filter((item) => item.activo !== false && Number(item.id_sucursal) === Number(selected.id_sucursal)).map((item) => <label key={item.id_servicio}><input type="checkbox" name="servicios" value={item.id_servicio} defaultChecked={(selected.servicios || []).some((assigned) => assigned.id_servicio === item.id_servicio)} /> {item.nombre}</label>)}</div></fieldset><ModalActions onCancel={() => setModal('')} busy={busy} label="Guardar servicios" /></form></Modal>}
    {modal === 'horario' && selected && <Modal title={`Nuevo horario · ${selected.nombre_completo || 'Profesional'}`} onClose={() => setModal('')}><form className="form-stack" onSubmit={addSchedule}><Feedback message={message} /><FormSelectField name="dia_semana" label="Día de la semana" options={DAY_NAMES.map((day, index) => [index, day])} placeholder="Selecciona día" /><div className="form-row"><Field label="Desde" name="hora_inicio" type="time" required /><Field label="Hasta" name="hora_fin" type="time" required /></div><p className="quiet-note">La pausa fija de almuerzo de 12:00 a 13:00 no admite reservas.</p><ModalActions onCancel={() => setModal('')} busy={busy} label="Agregar horario" /></form></Modal>}
  </PageFrame>;
}

function DataTable({ loading, rows: items, columns, render, emptyTitle, emptyText }) {
  return <section className="panel table-panel"><div className="table-scroll"><table><thead><tr>{columns.map((column) => <th key={column}>{column}</th>)}</tr></thead><tbody>{loading ? <tr><td colSpan={columns.length} className="table-message">Cargando datos…</td></tr> : items.length ? items.map((item) => <tr key={item.id_cita ?? item.id_servicio ?? item.id_profesional ?? item.id}>{render(item)}</tr>) : <tr><td colSpan={columns.length}><EmptyState title={emptyTitle} text={emptyText} /></td></tr>}</tbody></table></div></section>;
}
function Modal({ title, onClose, children }) { return <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}><section className="modal-card" role="dialog" aria-modal="true" aria-labelledby="modal-title"><header><div><p className="eyebrow">ADMINISTRACIÓN</p><h2 id="modal-title">{title}</h2></div><button className="icon-button close-button" onClick={onClose} aria-label="Cerrar">×</button></header>{children}</section></div>; }
function ModalActions({ onCancel, busy, label }) { return <div className="modal-actions"><button type="button" className="button button-quiet" onClick={onCancel}>Cancelar</button><button className="button button-primary" disabled={busy}>{busy ? 'Guardando…' : label}</button></div>; }

export default App;
