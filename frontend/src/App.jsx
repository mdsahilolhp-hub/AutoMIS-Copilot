import { useEffect, useMemo, useState } from 'react';

import {
  Activity,
  AlertTriangle,
  ArrowDownToLine,
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  BrainCircuit,
  Check,
  CheckCircle2,
  CircleHelp,
  ClipboardCheck,
  Database,
  FileBarChart,
  FileChartColumn,
  FileSpreadsheet,
  FileText,
  FileUp,
  Gauge,
  Layers3,
  LoaderCircle,
  LockKeyhole,
  LogOut,
  Menu,
  RefreshCw,
  ScanSearch,
  Search,
  ShieldCheck,
  Sparkles,
  Table2,
  Target,
  TrendingUp,
  WandSparkles,
  Workflow,
  X
} from 'lucide-react';

// FIX 1: recharts import was missing (caused crash when dashboard loaded data)
import {
  ResponsiveContainer,
  BarChart,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Bar,
  LineChart,
  Line
} from 'recharts';

// API URL: local development fallback; production URL comes from Render
const API = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

// FIX 2: money() helper was used everywhere but never defined
const money = value =>
  value === null || value === undefined || Number.isNaN(Number(value))
    ? '—'
    : Number(value).toLocaleString('en-IN', { maximumFractionDigits: 2 });

/* =====================================================
   APP AUTHENTICATION CONTROLLER
===================================================== */

function App() {
  const [user, setUser] = useState(null);
  const [guest, setGuest] = useState(false);
  const [authChecked, setAuthChecked] = useState(false);
  const [authError, setAuthError] = useState('');
  const [returningEmail, setReturningEmail] = useState(
  () => localStorage.getItem('automis_last_login_email') || ''
);

  const authRequest = async (endpoint, options = {}) => {
    const response = await fetch(`${API}/auth/${endpoint}`, {
      ...options,
      credentials: 'include',
      headers: {
        ...(options.headers || {}),
        'Content-Type': 'application/json'
      }
    });

    const result = await response.json().catch(() => ({}));

    if (!response.ok) {
      const detail = Array.isArray(result.detail)
        ? result.detail.map(item => item.msg || 'Invalid input').join(', ')
        : result.detail;

      throw new Error(detail || `Request failed (${response.status})`);
    }

    return result;
  };

  // Check whether a valid login session already exists.
  useEffect(() => {
    let active = true;

    const checkSession = async () => {
      try {
        const response = await fetch(`${API}/auth/me`, {
          method: 'GET',
          credentials: 'include'
        });

        if (response.ok) {
          const currentUser = await response.json();

          if (active) {
            setUser(currentUser);
            // FIX 3: removed leftover block that used undefined `mode` and `email`
            setAuthError('');
          }
        } else if (response.status !== 401) {
          const result = await response.json().catch(() => ({}));

          if (active) {
            setAuthError(
              result.detail || `Unable to verify session (${response.status}).`
            );
          }
        }
      } catch {
        if (active) {
          setAuthError('Cannot connect to the AutoMIS Copilot backend. Please check that the backend is running.');
        }
      } finally {
        if (active) setAuthChecked(true);
      }
    };

    checkSession();

    return () => {
      active = false;
    };
  }, []);

    const handleAuth = async (mode, firstName, email, password) => {
    setAuthError('');

    try {
      const requestBody = mode === 'register'
        ? { first_name: firstName, email, password }
        : { email, password };

      const currentUser = await authRequest(mode, {
        method: 'POST',
        body: JSON.stringify(requestBody)
      });

      setUser(currentUser);
      setGuest(false);
      setAuthError('');

      // FIX 3: saving the last login email now happens here, where mode/email exist
      if (mode === 'login') {
        const savedEmail = email.trim().toLowerCase();
        localStorage.setItem('automis_last_login_email', savedEmail);
        setReturningEmail(savedEmail);
      }

      return currentUser;
    } catch (error) {
      setAuthError(error.message);
      throw error;
    }
  };

  
  const handleGuest = () => {
    setAuthError('');
    setUser(null);
    setGuest(true);
  };

  const handleLogout = async () => {
    setAuthError('');

    if (guest) {
      setGuest(false);
      setUser(null);
      return;
    }

    try {
      await authRequest('logout', { method: 'POST' });
      setUser(null);
      setGuest(false);
    } catch (error) {
      setAuthError(error.message);
    }
  };

  if (!authChecked) {
    return (
      <div className="auth-loading">
        <div className="auth-loader">
          <Activity size={28} />
        </div>
        <h2>AutoMIS Copilot</h2>
        <p>Verifying your workspace...</p>
      </div>
    );
  }

  if (!user && !guest) {
    return (
      <AuthScreen
        onAuth={handleAuth}
        onGuest={handleGuest}
        error={authError}
      />
    );
  }

  return (
    <>
      {authError && (
        <div className="auth-floating-error">
          <span>{authError}</span>
          <button onClick={() => setAuthError('')} aria-label="Dismiss error">
            ×
          </button>
        </div>
      )}

      <Dashboard
        user={user}
        guest={guest}
        onLogout={handleLogout}
      />
    </>
  );
}

/* =====================================================
   LOGIN / REGISTER SCREEN
===================================================== */

function AuthScreen({ onAuth, onGuest, error }) {
  const [mode, setMode] = useState('login');
  const [firstName, setFirstName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [localError, setLocalError] = useState('');

  const isRegister = mode === 'register';

  const submit = async event => {
    event.preventDefault();
    setLocalError('');

    // FIX 4: password rule now matches the UI text (12 characters)
   if (isRegister && (password.length < 7 || password.length > 12)) {
  setLocalError('Your password must contain between 7 and 12 characters.');
  return;
}

    setBusy(true);

    try {
      await onAuth(mode, firstName.trim(), email.trim(), password);
    } catch {
      // The parent component displays the authentication error.
    } finally {
      setBusy(false);
    }
  };

  const changeMode = () => {
    setMode(isRegister ? 'login' : 'register');
    setLocalError('');
    setPassword('');
  };

  return (
    <main className="auth-screen">
      <div className="auth-background-orb orb-one" />
      <div className="auth-background-orb orb-two" />

      <section className="auth-card">
        <div className="auth-brand">
          <div className="auth-brand-icon">
            <Activity size={25} />
          </div>

          <div>
            <b>AutoMIS <span>Copilot</span></b>
            <small>SALES MIS AUTOMATION EDITION</small>
          </div>
        </div>

        <div className="auth-heading">
          <span className="auth-eyebrow">
            <ShieldCheck size={14} />
            SECURE WORKSPACE
          </span>

          <h1>
            {isRegister ? 'Create your account.' : 'Welcome'}
          </h1>

          <p>
            {isRegister
              ? 'Create your account to access your business analytics workspace.'
              : 'Sign in to continue to your business analytics workspace.'}
          </p>
        </div>

        {(localError || error) && (
          <div className="auth-error">
            <AlertTriangle size={16} />
            <span>{localError || error}</span>
          </div>
        )}

        <form className="auth-form" onSubmit={submit}>
        {isRegister && (
  <>
    <label htmlFor="auth-first-name">First name</label>
    <input
      id="auth-first-name"
      type="text"
      placeholder="Enter your first name"
      value={firstName}
      onChange={event => setFirstName(event.target.value)}
      autoComplete="given-name"
      minLength={1}
      maxLength={50}
      required
    />
  </>
)}
          <label htmlFor="auth-email">Email address</label>

          <input
            id="auth-email"
            type="email"
            placeholder="you@example.com"
            value={email}
            onChange={event => setEmail(event.target.value)}
            autoComplete="email"
            minLength={5}
            maxLength={255}
            required
          />

          <label htmlFor="auth-password">Password</label>

          <input
            id="auth-password"
            type="password"
            placeholder={isRegister ? '7 to 12 characters' : 'Enter your password'}
            value={password}
            onChange={event => setPassword(event.target.value)}
            autoComplete={isRegister ? 'new-password' : 'current-password'}
            minLength={isRegister ? 7 : 1}
            maxLength={isRegister ? 12 : 128}
            required
          />

          {isRegister && (
            <small className="auth-password-note">
             Use a password between 7 and 12 characters.
            </small>
          )}

          <button
            className="auth-submit"
            type="submit"
            disabled={busy}
          >
            {busy ? (
              <>
                <LoaderCircle className="spin" size={17} />
                Please wait...
              </>
            ) : (
              <>
                {isRegister ? 'Create account' : 'Sign in'}
                <ArrowRight size={17} />
              </>
            )}
          </button>
        </form>

        <div className="auth-switch">
          <span>
            {isRegister
              ? 'Already have an account?'
              : "Don't have an account?"}
          </span>

          <button type="button" onClick={changeMode}>
            {isRegister ? 'Sign in' : 'Create account'}
          </button>
        </div>

        <div className="auth-divider">
          <span>OR</span>
        </div>

        <button
          type="button"
          className="auth-guest"
          onClick={onGuest}
          disabled={busy}
        >
          <Database size={17} />
          Continue with Guest Demo
        </button>

        <div className="auth-security">
          <LockKeyhole size={14} />
          HTTP-only session authentication
        </div>
      </section>

      <div className="auth-footer">
        AutoMIS Copilot · Sales MIS Automation Edition · MVP 2.0
      </div>
    </main>
  );
}

/* =====================================================
   MAIN DASHBOARD
===================================================== */

function Dashboard({ user, guest, onLogout }) {
  const [data, setData] = useState(null);
  const [page, setPage] = useState('overview');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [mobileNav, setMobileNav] = useState(false);

  const [options, setOptions] = useState({
    drop_duplicates: true,
    trim_text: true,
    fill_numeric: 'Keep missing',
    fill_text: 'Keep missing'
  });

  const [search, setSearch] = useState('');

  const call = async (url, init = {}) => {
    const response = await fetch(url, {
      ...init,
      credentials: 'include'
    });

    if (!response.ok) {
      const result = await response.json().catch(() => ({}));

      const detail = Array.isArray(result.detail)
        ? result.detail.map(item => item.msg || 'Invalid input').join(', ')
        : result.detail;

      throw new Error(detail || `Request failed (${response.status})`);
    }

    return response;
  };

  const loadSample = async () => {
    setBusy(true);
    setError('');

    try {
      const response = await call(`${API}/sample`, {
        method: 'POST'
      });

      setData(await response.json());
      setPage('overview');
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  // Automatically load the sample dataset when Guest Demo is selected.
  useEffect(() => {
    if (guest) {
      loadSample();
    }
  }, [guest]);

  const upload = async event => {
    const file = event.target.files?.[0];
    if (!file) return;

    setBusy(true);
    setError('');

    try {
      const formData = new FormData();
      formData.append('file', file);

      const response = await call(`${API}/upload`, {
        method: 'POST',
        body: formData
      });

      setData(await response.json());
      setPage('overview');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      event.target.value = '';
    }
  };

  const refresh = async () => {
    if (!data) return;

    try {
      const response = await call(`${API}/dataset/${data.session_id}`);
      setData(await response.json());
    } catch (err) {
      setError(err.message);
    }
  };

  const apply = async () => {
    if (!data) return;

    setBusy(true);
    setError('');

    try {
      const response = await call(`${API}/clean/${data.session_id}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(options)
      });

      setData(await response.json());
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const download = async type => {
    if (!data) return;

    setBusy(true);
    setError('');

    try {
      const response = await call(`${API}/${type}/${data.session_id}`);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');

      anchor.href = url;
      anchor.download =
        type === 'export'
          ? 'AutoMIS_Copilot_MIS_Report.xlsx'
          : type === 'export-word'
            ? 'AutoMIS_Copilot_Business_Report.docx'
            : 'AutoMIS_Copilot_Cleaned_Data.csv';

      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();

      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const filtered = useMemo(
    () =>
      (data?.preview || []).filter(row =>
        JSON.stringify(row).toLowerCase().includes(search.toLowerCase())
      ),
    [data, search]
  );

    const sections = [
    { id: 'overview', label: 'Overview', icon: Activity },
    { id: 'quality', label: 'Data Quality', icon: ShieldCheck },
    { id: 'clean', label: 'Data Cleaning', icon: WandSparkles },
    { id: 'insights', label: 'Insights', icon: BarChart3 },
    { id: 'export', label: 'Report Centre', icon: ArrowDownToLine }
  ];

 const active = sections.find(section => section.id === page);
const metricEntries = Object.entries(data?.metrics || {});

const universal = data?.universal_analytics || {};
const universalMetrics = Object.entries(universal.metrics || {});

const businessMetrics = universalMetrics.filter(
  ([label]) => !/records|columns|missing cells|duplicate rows/i.test(label)
);

const displayedMetrics = (
  businessMetrics.length ? businessMetrics : universalMetrics
).slice(0, 4);

const metricValue = (label, value) =>
  /revenue|profit|sales|transaction|salary|spend|cost|price|income|expense|balance/i.test(label)
    ? `₹${money(value)}`
    : money(value);

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileNav ? 'mobile-open' : ''}`}>
        <div className="brand">
          <div className="brand-mark">
            <Activity size={21} />
          </div>

          <div>
            <b>AutoMIS <span>Copilot</span></b>
          </div>

          <button
            className="icon-btn mobile-close"
            onClick={() => setMobileNav(false)}
            aria-label="Close navigation"
          >
            <X size={18} />
          </button>
        </div>

        <div className="workspace-label">WORKSPACE</div>

        <nav>
          {sections.map(item => (
            <button
              key={item.id}
              className={`nav-item ${page === item.id ? 'active' : ''}`}
              onClick={() => {
                setPage(item.id);
                setMobileNav(false);
              }}
            >
              <item.icon size={18} />
              <span>{item.label}</span>
              {page === item.id && <span className="nav-dot" />}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="local-card">
            <div className="local-icon">
              <ShieldCheck size={17} />
            </div>

            <div>
              <b>Private workspace</b>
              <small>Files stay on this computer</small>
            </div>
          </div>

          <div className="user-row">
            <div className="avatar">
              {guest
                ? 'G'
                : (user?.email?.[0] || 'U').toUpperCase()}
            </div>

            <div className="user-details">
              <b>{guest ? 'Guest workspace' : user?.email}</b>
              <small>
                {guest ? 'Demo session' : 'Authenticated session'}
              </small>
            </div>

            <button
              className="logout-btn"
              onClick={onLogout}
              title={guest ? 'Exit demo' : 'Logout'}
              aria-label={guest ? 'Exit guest demo' : 'Logout'}
            >
              <LogOut size={17} />
            </button>
          </div>
        </div>
      </aside>

      {mobileNav && (
        <div
          className="scrim"
          onClick={() => setMobileNav(false)}
        />
      )}

      <main className="main-area">
        <header className="topbar">
          <div className="top-left">
            <button
              className="icon-btn menu-btn"
              onClick={() => setMobileNav(true)}
              aria-label="Open navigation"
            >
              <Menu size={20} />
            </button>

            <span className="crumb">Workspace</span>
            <span className="crumb-sep">/</span>
            <b>{active?.label}</b>
          </div>

          <div className="top-actions">
            <span className="status">
              <i />
              {guest ? 'Guest demo' : 'Authenticated workspace'}
            </span>

            <button className="help-btn">
              <CircleHelp size={17} />
              Help
            </button>
          </div>
        </header>

        <div className="content">
          <div className="page-heading">
            <div>
              {/* FIX: removed duplicated nested <div className="eyebrow"> */}
              <div className="eyebrow">
                {user?.first_name
                  ? `Welcome, ${user.first_name}! 👋`
                  : guest
                    ? 'Welcome, Guest! 👋'
                    : 'Welcome! 👋'}
              </div>

              <h1>
                {page === 'overview'
                  ? 'Business overview'
                  : page === 'quality'
                    ? 'Data quality assessment'
                    : page === 'clean'
                      ? 'Smart data cleaning'
                      : page === 'insights'
                        ? 'Management insights'
                        : 'Report centre'}
              </h1>

              <p>
                {page === 'overview'
                  ? 'A clear view of your sales performance and dataset health.'
                  : page === 'quality'
                    ? 'Understand missing values, duplicates and potential statistical outliers.'
                    : page === 'clean'
                      ? 'Review and approve changes before they are applied to your working copy.'
                      : page === 'insights'
                        ? 'Turn your sales data into useful management observations.'
                        : 'Export your cleaned dataset and management-ready Excel workbook.'}
              </p>
            </div>

            <div className="heading-actions">
              <label className="btn btn-secondary">
                <FileUp size={16} />
                Upload data
                <input
                  type="file"
                  accept=".csv,.xlsx,.xls"
                  onChange={upload}
                  hidden
                />
              </label>

              <button
                className="btn btn-primary"
                onClick={loadSample}
                disabled={busy}
              >
                <Database size={16} />
                Try sample data
              </button>
            </div>
          </div>

          {error && (
            <div className="error-banner">
              <AlertTriangle size={17} />
              {error}
              <button
                onClick={() => setError('')}
                aria-label="Dismiss error"
              >
                <X size={16} />
              </button>
            </div>
          )}

          {busy && (
            <div className="busy-line">
              <LoaderCircle className="spin" size={16} />
              Processing your dataset…
            </div>
          )}

          {!data ? (
            <LandingPage
              page={page}
              upload={upload}
              loadSample={loadSample}
              busy={busy}
            />
          ) : (
            <>
              <div className="dataset-strip">
                <div className="dataset-file">
                  <div className="file-icon">
                    <FileSpreadsheet size={18} />
                  </div>

                  <div>
                    <b>{data.filename}</b>
                    <small>
                      {data.profile.rows.toLocaleString()} rows ·{' '}
                      {data.profile.columns} columns ·{' '}
                      {data.profile.memory_mb} MB in memory
                    </small>
                  </div>
                </div>

                <div className="dataset-meta">
                  <span className="pill success">
                    <CheckCircle2 size={13} />
                    Dataset loaded
                  </span>

                  <button
                    className="text-btn"
                    onClick={() => setData(null)}
                  >
                    Change dataset
                  </button>
                </div>
              </div>

              {page === 'overview' && (
                <>
                  <div className="overview-motion">
                    <span className="motion-orb" />
                    <span className="motion-orb second" />
                    <span className="motion-caption">
                      <Activity size={15} />
                      Live dataset overview
                    </span>
                  </div>

                  <div className="metric-grid">
  {displayedMetrics.map(([label, value], index) => (
    <Metric
      key={label}
      icon={[ArrowUpRight, Activity, Database, TrendingUp][index]}
      label={label}
      value={metricValue(label, value)}
      note={universal.dataset_label || 'Universal analytics'}
      tone={['blue', 'violet', 'green', 'amber'][index]}
    />
  ))}

  <Metric
    icon={AlertTriangle}
    label="Data issues"
    value={money(data.profile.duplicates + data.profile.missing_cells)}
    note={`${data.profile.duplicates} duplicates · ${data.profile.missing_cells} missing`}
    tone="amber"
  />
</div>

                  <div className="grid-two">
                    <section className="panel">
                      <PanelTitle
                      title={`${universal.dataset_label || 'Dataset'} breakdown`}
                      subtitle="Charts generated from detected dataset columns"
                      />

                     <div className="chart-wrap">
                       {universal.charts?.length ? (
                       <div className="universal-chart-list">
                       {universal.charts.map((chart, index) => (
                            <UniversalChart
                             key={`${chart.title}-${index}`}
                             chart={chart}
                             />
                             ))}
                         </div>
                            ) : (
                          <EmptyChart text="No suitable chart could be generated for this dataset." />
                          )}
                      </div>
                    </section>

                    <section className="panel">
                      <PanelTitle
                        title="Dataset health"
                        subtitle="Quick data quality indicators"
                      />

                      <div className="health-list">
                        <HealthRow
                          label="Exact duplicate rows"
                          value={data.profile.duplicates}
                          total={Math.max(data.profile.rows, 1)}
                          tone="amber"
                        />

                        <HealthRow
                          label="Missing cells"
                          value={data.profile.missing_cells}
                          total={Math.max(data.profile.rows * data.profile.columns, 1)}
                          tone="violet"
                        />

                        <HealthRow
                          label="Columns profiled"
                          value={data.profile.columns}
                          total={data.profile.columns}
                          tone="blue"
                        />

                        <div className="health-foot">
                          <ShieldCheck size={17} />
                          <span>
                            Original upload is preserved. Cleaning affects a separate working copy.
                          </span>
                        </div>
                      </div>
                    </section>
                  </div>

                  {universal.dataset_type === 'sales' && (
  <>
    <ProductProfitabilityPanel
      rows={data.product_profitability || []}
    />

    {data.monthly_data?.length > 0 && (
      <section className="panel trend-panel">
        <PanelTitle
          title="Monthly sales trend"
          subtitle="Month-by-month sales movement from your dataset"
        />
        <MonthlyTrend rows={data.monthly_data} />
      </section>
    )}
  </>
)}

                  <section className="panel">
                    <div className="panel-head">
                      <PanelTitle
                        title="Dataset preview"
                        subtitle="First 100 rows from the uploaded source"
                      />

                      <div className="search-box">
                        <Search size={15} />
                        <input
                          placeholder="Search rows…"
                          value={search}
                          onChange={event => setSearch(event.target.value)}
                        />
                      </div>
                    </div>

                    <DataTable rows={filtered.slice(0, 12)} />
                  </section>
                </>
              )}

              {page === 'quality' && (
                <>
                  <div className="metric-grid compact">
                    <Metric
                      icon={Table2}
                      label="Rows analysed"
                      value={money(data.profile.rows)}
                      note="Source records"
                      tone="blue"
                    />

                    <Metric
                      icon={Database}
                      label="Columns"
                      value={money(data.profile.columns)}
                      note={`${data.profile.numeric_columns.length} numeric fields`}
                      tone="violet"
                    />

                    <Metric
                      icon={AlertTriangle}
                      label="Duplicates"
                      value={money(data.profile.duplicates)}
                      note="Exact duplicate rows"
                      tone="amber"
                    />

                    <Metric
                      icon={Activity}
                      label="Missing cells"
                      value={money(data.profile.missing_cells)}
                      note="Across all columns"
                      tone="green"
                    />
                  </div>

                  <section className="panel">
                    <PanelTitle
                      title="Column-level quality"
                      subtitle="Missing values, data types and distinct values"
                    />
                    <DataTable rows={data.quality} />
                  </section>

                  <section className="panel">
                    <PanelTitle
                      title="Potential numeric outliers"
                      subtitle="Interquartile range (IQR) method · review flags, not automatic errors"
                    />

                    <DataTable rows={data.outliers} />

                    {!data.outliers.length && (
                      <div className="empty-note">
                        No IQR outliers detected, or there are too few observations to assess.
                      </div>
                    )}
                  </section>
                </>
              )}

              {page === 'clean' && (
                <>
                  <div className="notice">
                    <ShieldCheck size={19} />
                    <div>
                      <b>Approval required</b>
                      <span>
                        The original uploaded dataset remains unchanged. Review each option before applying it to the working copy.
                      </span>
                    </div>
                  </div>

                  <div className="clean-grid">
                    <section className="panel">
                      <PanelTitle
                        title="Cleaning rules"
                        subtitle="Choose the actions to apply"
                      />

                      <div className="option-list">
                        <Toggle
                          label="Remove exact duplicate rows"
                          detail="Keep the first occurrence of identical rows."
                          checked={options.drop_duplicates}
                          onChange={v => setOptions({
                            ...options,
                            drop_duplicates: v
                          })}
                        />

                        <Toggle
                          label="Trim whitespace"
                          detail="Remove leading and trailing spaces from text values."
                          checked={options.trim_text}
                          onChange={v => setOptions({
                            ...options,
                            trim_text: v
                          })}
                        />

                        <div className="select-rule">
                          <label>Missing numeric values</label>

                          <select
                            value={options.fill_numeric}
                            onChange={event => setOptions({
                              ...options,
                              fill_numeric: event.target.value
                            })}
                          >
                            <option>Keep missing</option>
                            <option>Median</option>
                            <option>Mean</option>
                            <option>Zero</option>
                          </select>

                          <small>
                            Median or mean imputation changes data values. Apply only when justified.
                          </small>
                        </div>

                        <div className="select-rule">
                          <label>Missing text values</label>

                          <select
                            value={options.fill_text}
                            onChange={event => setOptions({
                              ...options,
                              fill_text: event.target.value
                            })}
                          >
                            <option>Keep missing</option>
                            <option>Mode</option>
                            <option>Unknown</option>
                          </select>
                        </div>
                      </div>

                      <button
                        className="btn btn-primary apply-btn"
                        onClick={apply}
                        disabled={busy}
                      >
                        <WandSparkles size={17} />
                        Apply approved cleaning
                      </button>
                    </section>

                    <section className="panel">
                      <PanelTitle
                        title="Cleaning summary"
                        subtitle="Before and after comparison"
                      />

                      <div className="compare-row">
                        <div>
                          <small>Original rows</small>
                          <b>{data.profile.rows}</b>
                        </div>

                        <div className="compare-arrow">→</div>

                        <div>
                          <small>Working rows</small>
                          <b>{data.working_profile.rows}</b>
                        </div>
                      </div>

                      <div className="compare-row">
                        <div>
                          <small>Original missing cells</small>
                          <b>{data.profile.missing_cells}</b>
                        </div>

                        <div className="compare-arrow">→</div>

                        <div>
                          <small>Working missing cells</small>
                          <b>{data.working_profile.missing_cells}</b>
                        </div>
                      </div>

                      <div className="audit-box">
                        <b>
                          <CheckCircle2 size={16} />
                          Cleaning audit trail
                        </b>

                        {data.audit_log.map((line, index) => (
                          <p key={index}>• {line}</p>
                        ))}
                      </div>
                    </section>
                  </div>

                  <section className="panel">
                    <PanelTitle
                      title="Working dataset preview"
                      subtitle="Preview after approved cleaning actions"
                    />
                    <DataTable rows={data.cleaned_preview.slice(0, 12)} />
                  </section>
                </>
              )}

              {page === 'insights' && (
                <>
                  <div className="metric-grid">
                    {universalMetrics.map(([key, value], index) => (
                      <Metric
                        key={key}
                        icon={index === 0 ? ArrowUpRight : Activity}
                        label={key}
                        value={metricValue(key, value)}
                        note="Calculated from working data"
                        tone={['blue', 'violet', 'green', 'amber'][index % 4]}
                      />
                    ))}
                  </div>

                  <section className="panel">
                    <PanelTitle
                      title="Automated observations"
                      subtitle="Rule-based insights generated locally"
                    />

                    <div className="insight-list">
                      {(universal.insights || data.insights || []).map((observation, index) => (
                        <div className="insight-item" key={index}>
                          <div className="insight-icon">
                            <Sparkles size={16} />
                          </div>
                          <p>{observation}</p>
                        </div>
                      ))}
                    </div>

                    <div className="disclaimer">
                      These are deterministic, rule-based observations—not generative AI conclusions. Validate them against your business context.
                    </div>
                  </section>

                 {universal.dataset_type === 'sales' && data.monthly_data?.length > 0 && (
  <section className="panel">
    <PanelTitle
      title="Monthly sales trend"
      subtitle="Sales totals grouped by calendar month"
    />
    <MonthlyTrend rows={data.monthly_data} />
  </section>
)}
                </>
              )}

              {page === 'export' && (
                <>
                  <section className="export-hero">
                    <div className="export-icon">
                      <FileSpreadsheet size={28} />
                    </div>

                    <div>
                      <h2>Your MIS report is ready to generate</h2>
                      <p>
                        Export the current working dataset, refreshed column quality assessment and cleaning audit trail.
                      </p>
                    </div>
                  </section>

                  <div className="export-grid">
                    <ExportCard
                      icon={FileSpreadsheet}
                      title="Management report"
                      detail="Excel workbook with Cleaned Data, Data Quality and Audit Log sheets."
                      button="Download Excel report"
                      onClick={() => download('export')}
                    />

                    <ExportCard
                      icon={FileText}
                      title="Business analysis report"
                      detail="Detailed Word report with product profit-margin classifications (High Profit, Low Profit, Loss and Break-Even), category-wise performance, regional results and recommendations."
                      button="Download Word report (.docx)"
                      onClick={() => download('export-word')}
                    />

                    <ExportCard
                      icon={Table2}
                      title="Cleaned dataset"
                      detail="A portable CSV file containing your current working dataset."
                      button="Download cleaned CSV"
                      onClick={() => download('export-csv')}
                    />
                  </div>

                  <section className="panel" style={{ marginTop: '24px' }}>
                    <PanelTitle
                      title="Included in the workbook"
                      subtitle="The generated Excel file contains"
                    />

                    <div className="included-grid">
                      <span><Check size={16} /> Cleaned Data</span>
                      <span><Check size={16} /> Data Quality</span>
                      <span><Check size={16} /> Cleaning Audit Log</span>
                      <span><Check size={16} /> Product Profitability</span>
                    </div>
                  </section>
                </>
              )}
            </>
          )}
        </div>
      </main>
    </div>
  );
}

/* =====================================================
   PRE-UPLOAD LANDING PAGES
===================================================== */

const landingStyles = `
.landing-page {
  position: relative;
  overflow: hidden;
  min-height: 470px;
  padding: 34px;
  border: 1px solid rgba(111, 147, 201, .19);
  border-radius: 22px;
  background:
    radial-gradient(ellipse at 80% 15%, rgba(60, 110, 210, .13), transparent 40%),
    linear-gradient(135deg, #101d30 0%, #0c1727 55%, #101d30 100%);
  animation: landingEnter .65s ease both;
}
.landing-page::before {
  content: "";
  position: absolute;
  width: 380px;
  height: 380px;
  right: -130px;
  top: -180px;
  border: 1px solid rgba(102, 157, 255, .13);
  border-radius: 50%;
  box-shadow: 0 0 0 35px rgba(102,157,255,.025), 0 0 0 75px rgba(102,157,255,.018);
  pointer-events: none;
}
@keyframes landingEnter {
  from { opacity: 0; transform: translateY(13px); }
  to { opacity: 1; transform: translateY(0); }
}
.landing-topline {
  display: flex;
  align-items: center;
  gap: 9px;
  color: #85b5ff;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 2px;
  text-transform: uppercase;
}
.landing-topline svg { filter: drop-shadow(0 0 8px rgba(92,153,255,.6)); }
.landing-heading {
  max-width: 760px;
  margin-top: 22px;
  color: #f0f5ff;
  font-size: clamp(30px, 4vw, 46px);
  line-height: 1.12;
  letter-spacing: -1.7px;
  font-weight: 750;
}
.landing-heading em {
  color: #79aaff;
  font-style: normal;
}
.landing-description {
  max-width: 680px;
  margin-top: 15px;
  color: #9baac0;
  font-size: 14px;
  line-height: 1.8;
}
.landing-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 25px;
}
.landing-feature-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 13px;
  margin-top: 34px;
}
.landing-feature {
  position: relative;
  overflow: hidden;
  min-height: 112px;
  padding: 17px;
  border: 1px solid rgba(125,157,204,.16);
  border-radius: 14px;
  background: rgba(19,34,55,.76);
  animation: featureRise .55s ease both;
  transition: transform .25s ease, border-color .25s ease, background .25s ease;
}
.landing-feature:nth-child(2) { animation-delay: .09s; }
.landing-feature:nth-child(3) { animation-delay: .18s; }
.landing-feature:hover {
  transform: translateY(-5px);
  border-color: rgba(105,157,255,.48);
  background: rgba(27,47,76,.9);
}
@keyframes featureRise {
  from { opacity: 0; transform: translateY(16px); }
  to { opacity: 1; transform: translateY(0); }
}
.landing-feature-icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  margin-bottom: 12px;
  color: #8db7ff;
  border: 1px solid rgba(113,160,255,.22);
  border-radius: 10px;
  background: rgba(70,120,210,.12);
}
.landing-feature b {
  display: block;
  color: #e4edfb;
  font-size: 13px;
  margin-bottom: 5px;
}
.landing-feature small {
  display: block;
  color: #8394ad;
  font-size: 11px;
  line-height: 1.55;
}
.landing-footer {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 9px;
  margin-top: 25px;
  color: #70829c;
  font-size: 11px;
}
.landing-footer span { color: #405673; }
.landing-visual {
  position: absolute;
  right: 8%;
  top: 48px;
  width: 155px;
  height: 155px;
  display: grid;
  place-items: center;
  opacity: .92;
  pointer-events: none;
}
.landing-ring {
  position: absolute;
  inset: 0;
  border: 1px solid rgba(105,159,255,.35);
  border-radius: 50%;
  animation: landingRotate 18s linear infinite;
}
.landing-ring::before, .landing-ring::after {
  content: "";
  position: absolute;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #75aaff;
  box-shadow: 0 0 14px #5796ff;
}
.landing-ring::before { top: 14px; left: 24px; }
.landing-ring::after { bottom: 20px; right: 15px; }
.landing-ring.ring-two {
  inset: 17px;
  border-style: dashed;
  border-color: rgba(115,174,255,.26);
  animation-direction: reverse;
  animation-duration: 13s;
}
.landing-core {
  display: grid;
  place-items: center;
  width: 65px;
  height: 65px;
  border: 1px solid rgba(122,174,255,.5);
  border-radius: 22px;
  color: #a8caff;
  background: linear-gradient(145deg, rgba(65,117,203,.3), rgba(25,45,78,.9));
  box-shadow: 0 0 35px rgba(63,128,238,.25), inset 0 0 20px rgba(104,158,255,.1);
  animation: corePulse 3s ease-in-out infinite;
}
@keyframes landingRotate { to { transform: rotate(360deg); } }
@keyframes corePulse {
  0%,100% { transform: scale(1); box-shadow: 0 0 25px rgba(63,128,238,.2); }
  50% { transform: scale(1.07); box-shadow: 0 0 42px rgba(63,128,238,.4); }
}
.landing-status {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  margin-top: 20px;
  padding: 7px 11px;
  border: 1px solid rgba(85,190,150,.2);
  border-radius: 30px;
  background: rgba(41,145,111,.08);
  color: #80d8b4;
  font-size: 10px;
  letter-spacing: .7px;
}
.landing-status i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #61d5a4;
  box-shadow: 0 0 10px #61d5a4;
  animation: statusBlink 1.5s infinite;
}
@keyframes statusBlink { 50% { opacity: .35; } }
.landing-action-primary {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  padding: 12px 17px;
  border: 0;
  border-radius: 10px;
  color: #fff;
  background: linear-gradient(110deg, #3976dc, #526fe2);
  box-shadow: 0 7px 24px rgba(55,111,220,.2);
  font-size: 13px;
  font-weight: 650;
  cursor: pointer;
  transition: transform .2s, box-shadow .2s;
}
.landing-action-primary:hover {
  transform: translateY(-2px);
  box-shadow: 0 10px 28px rgba(55,111,220,.35);
}
.landing-action-secondary {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  padding: 11px 16px;
  border: 1px solid rgba(132,159,198,.24);
  border-radius: 10px;
  color: #c1cde0;
  background: rgba(22,37,59,.65);
  font-size: 13px;
  cursor: pointer;
  transition: background .2s, border-color .2s;
}
.landing-action-secondary:hover {
  background: rgba(43,67,101,.65);
  border-color: rgba(132,175,255,.45);
}
.landing-action-primary:disabled, .landing-action-secondary:disabled {
  opacity: .55;
  cursor: wait;
}
@media(max-width: 850px) {
  .landing-visual { right: 5%; top: 25px; transform: scale(.75); transform-origin: top right; }
  .landing-heading, .landing-description { max-width: 75%; }
}
@media(max-width: 620px) {
  .landing-page { padding: 23px 18px; }
  .landing-visual { position: relative; right: auto; top: auto; margin: 0 auto 12px; transform: scale(.85); }
  .landing-heading, .landing-description { max-width: 100%; }
  .landing-feature-grid { grid-template-columns: 1fr; }
  .landing-feature { min-height: 90px; }
}
`;

function LandingPage({ page, upload, loadSample, busy }) {
  const pages = {
    quality: {
      eyebrow: 'DATA QUALITY INTELLIGENCE',
      title: <>Know your data.<br /><em>Trust your decisions.</em></>,
      description: 'Run a structured health check on your spreadsheet before using it for business reporting. AutoMIS Copilot profiles columns and highlights potential data problems.',
      icon: ScanSearch,
      features: [
        {
          icon: AlertTriangle,
          title: 'Missing-value analysis',
          detail: 'Identify blank cells and understand where information is incomplete.'
        },
        {
          icon: CopyIcon,
          title: 'Duplicate detection',
          detail: 'Find repeated records that may affect your reporting accuracy.'
        },
        {
          icon: Gauge,
          title: 'Outlier detection',
          detail: 'Flag unusual numeric values using statistical checks.'
        }
      ],
      status: 'READY FOR DATA INSPECTION'
    },

    clean: {
      eyebrow: 'CONTROLLED DATA CLEANING',
      title: <>Clean your data.<br /><em>Stay in control.</em></>,
      description: 'Prepare your spreadsheet with a transparent, approval-based cleaning workflow. Review the available actions before applying them to your working dataset.',
      icon: WandSparkles,
      features: [
        {
          icon: RefreshCw,
          title: 'Duplicate removal',
          detail: 'Choose whether exact duplicate records should be removed.'
        },
        {
          icon: Workflow,
          title: 'Missing-value handling',
          detail: 'Select appropriate rules for numeric and text fields.'
        },
        {
          icon: ClipboardCheck,
          title: 'Cleaning audit trail',
          detail: 'Review the changes applied to your working copy.'
        }
      ],
      status: 'APPROVAL-BASED WORKFLOW'
    },

    insights: {
      eyebrow: 'BUSINESS INTELLIGENCE',
      title: <>Understand your sales.<br /><em>Discover what matters.</em></>,
      description: 'Convert raw sales records into management-friendly metrics and observations. Explore business performance, trends and product profitability.',
      icon: BrainCircuit,
      features: [
        {
          icon: Target,
          title: 'Business KPIs',
          detail: 'Review sales totals, average transactions and order metrics.'
        },
        {
          icon: TrendingUp,
          title: 'Sales trends',
          detail: 'Explore monthly sales movement and category or regional results.'
        },
        {
          icon: Sparkles,
          title: 'MIS observations',
          detail: 'Generate useful rule-based business observations from your data.'
        }
      ],
      status: 'LOCAL MIS ANALYTICS'
    },

    export: {
      eyebrow: 'MANAGEMENT REPORT GENERATION',
      title: <>From spreadsheet.<br /><em>To professional reports.</em></>,
      description: 'Generate practical business deliverables from your working dataset. Export an Excel MIS workbook, a Word business report or a cleaned CSV file.',
      icon: FileBarChart,
      features: [
        {
          icon: FileSpreadsheet,
          title: 'Excel MIS workbook',
          detail: 'Export cleaned data, quality information and the cleaning audit log.'
        },
        {
          icon: FileText,
          title: 'Word business report',
          detail: 'Generate a structured business analysis report.'
        },
        {
          icon: FileChartColumn,
          title: 'Cleaned CSV file',
          detail: 'Download your current working dataset in portable CSV format.'
        }
      ],
      status: 'REPORTS READY TO GENERATE'
    }
  };

  // Original Overview welcome page is preserved.
  if (page === 'overview') {
    return (
      <section className="welcome-card">
        <div className="welcome-art">
          <div className="art-orbit orbit-one" />
          <div className="art-orbit orbit-two" />
          <div className="art-core">
            <Sparkles size={34} />
          </div>
        </div>

        <div className="welcome-copy">
          <span className="pill">
            <i />
            LOCAL-FIRST ANALYTICS
          </span>

          <h2>
            Your spreadsheets.<br />
            <em>Clear business decisions.</em>
          </h2>

          <p>
            Upload an Excel or CSV file to profile data quality, approve cleaning actions,
            explore sales insights and generate an MIS report.
          </p>

          <div className="welcome-actions">
            <label className="btn btn-primary btn-large">
              <FileUp size={18} />
              Upload Excel or CSV
              <input
                type="file"
                accept=".csv,.xlsx,.xls"
                onChange={upload}
                hidden
              />
            </label>

            <button
              className="btn btn-secondary btn-large"
              onClick={loadSample}
              disabled={busy}
            >
              <Database size={17} />
              Load sample dataset
            </button>
          </div>

          <div className="file-note">
            CSV, XLSX or XLS <span>•</span> Up to 200 MB <span>•</span> No API key required
          </div>
        </div>
      </section>
    );
  }

  const current = pages[page] || pages.quality;
  const MainIcon = current.icon;

  return (
    <>
      <style>{landingStyles}</style>

      <section className="landing-page">
        <div className="landing-visual">
          <div className="landing-ring" />
          <div className="landing-ring ring-two" />
          <div className="landing-core">
            <MainIcon size={29} />
          </div>
        </div>

        <div className="landing-topline">
          <MainIcon size={16} />
          {current.eyebrow}
        </div>

        <h2 className="landing-heading">{current.title}</h2>

        <p className="landing-description">
          {current.description}
        </p>

        <div className="landing-actions">
          <label className="landing-action-primary">
            <FileUp size={17} />
            Upload Excel or CSV
            <input
              type="file"
              accept=".csv,.xlsx,.xls"
              onChange={upload}
              hidden
            />
          </label>

          <button
            className="landing-action-secondary"
            onClick={loadSample}
            disabled={busy}
          >
            <Database size={17} />
            Load sample dataset
            <ArrowRight size={15} />
          </button>
        </div>

        <div className="landing-feature-grid">
          {current.features.map(feature => {
            const Icon = feature.icon;

            return (
              <div className="landing-feature" key={feature.title}>
                <div className="landing-feature-icon">
                  <Icon size={19} />
                </div>
                <b>{feature.title}</b>
                <small>{feature.detail}</small>
              </div>
            );
          })}
        </div>

        <div className="landing-status">
          <i />
          {current.status}
        </div>

        <div className="landing-footer">
          <LockKeyhole size={13} />
          Local-first processing
          <span>•</span>
          CSV, XLSX or XLS
          <span>•</span>
          No API key required
        </div>
      </section>
    </>
  );
}

function CopyIcon(props) {
  return <Layers3 {...props} />;
}

/* =====================================================
   PRODUCT PROFITABILITY
===================================================== */

function UniversalChart({ chart }) {
  const data = chart.data || [];
  const xKey = chart.x_key;
  const yKey = chart.y_key;

  if (!data.length || !xKey || !yKey) {
    return null;
  }

  const common = (
    <>
      <CartesianGrid
        strokeDasharray="3 3"
        vertical={false}
        stroke="#2b3b52"
      />

      <XAxis
        dataKey={xKey}
        tickLine={false}
        axisLine={false}
        tick={{ fill: '#8792a5', fontSize: 12 }}
      />

      <YAxis
        tickLine={false}
        axisLine={false}
        tick={{ fill: '#8792a5', fontSize: 11 }}
      />

      <Tooltip
        contentStyle={{
          background: '#111d2d',
          border: '1px solid #30415b',
          borderRadius: 12,
          color: '#e7edf8'
        }}
      />
    </>
  );

  return (
    <section className="universal-chart">
      <PanelTitle
        title={chart.title || 'Dataset chart'}
        subtitle="Automatically generated analysis"
      />

      <ResponsiveContainer width="100%" height={270}>
        {chart.type === 'line' ? (
          <LineChart data={data}>
            {common}
            <Line
              type="monotone"
              dataKey={yKey}
              stroke="#4d83ee"
              strokeWidth={3}
              dot={{ r: 4 }}
            />
          </LineChart>
        ) : (
          <BarChart data={data}>
            {common}
            <Bar
              dataKey={yKey}
              fill="#4d83ee"
              radius={[7, 7, 0, 0]}
              maxBarSize={52}
            />
          </BarChart>
        )}
      </ResponsiveContainer>
    </section>
  );
}

function ProductProfitabilityPanel({ rows = [] }) {
  if (!rows.length) {
    return (
      <section className="panel">
        <PanelTitle
          title="Product profitability"
          subtitle="Add a product column and profit data (or revenue plus cost) to calculate status"
        />

        <div className="empty-note">
          Product profitability is unavailable for this dataset. Revenue alone is not treated as profit.
        </div>
      </section>
    );
  }

  const counts = rows.reduce((acc, row) => {
    acc[row.status] = (acc[row.status] || 0) + 1;
    return acc;
  }, {});

  return (
    <section className="panel">
      <PanelTitle
        title="Product profitability"
        subtitle="Default classification: High Profit ≥20% margin · Low Profit 0–<20% · Loss <0% · Break-Even = 0%"
      />

      <div className="profit-status-summary">
        {Object.entries(counts).map(([status, count]) => (
          <span
            className={`profit-pill ${status.toLowerCase().replaceAll(' ', '-')}`}
            key={status}
          >
            {status}: {count}
          </span>
        ))}
      </div>

      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              {['Product', 'Revenue', 'Profit / Loss', 'Margin', 'Status'].map(column => (
                <th key={column}>{column}</th>
              ))}
            </tr>
          </thead>

          <tbody>
            {rows.map((row, index) => (
              <tr key={`${row.product}-${index}`}>
                <td>{row.product}</td>
                <td>
                  {row.revenue == null
                    ? 'Not available'
                    : `₹${money(row.revenue)}`}
                </td>
                <td>
                  {row.profit == null
                    ? 'Not available'
                    : `₹${money(row.profit)}`}
                </td>
                <td>
                  {row.profit_margin == null
                    ? 'Not available'
                    : `${row.profit_margin.toFixed(2)}%`}
                </td>
                <td>
                  <span className={`profit-pill ${row.status.toLowerCase().replaceAll(' ', '-')}`}>
                    {row.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

/* =====================================================
   CHARTS AND REUSABLE DASHBOARD COMPONENTS
===================================================== */

function MonthlyTrend({ rows = [] }) {
  if (!rows?.length) {
    return (
      <EmptyChart text="A monthly trend needs a recognizable date column and numeric sales column." />
    );
  }

  const formatted = rows.map(item => ({
    ...item,
    shortMonth: new Date(`${item.month}-01T00:00:00`).toLocaleDateString(
      'en-IN',
      { month: 'short', year: '2-digit' }
    )
  }));

  return (
    <div className="monthly-chart">
      <ResponsiveContainer width="100%" height={290}>
        <LineChart
          data={formatted}
          margin={{ top: 18, right: 18, left: 4, bottom: 4 }}
        >
          <CartesianGrid
            strokeDasharray="4 5"
            vertical={false}
            stroke="#273449"
          />

          <XAxis
            dataKey="shortMonth"
            tickLine={false}
            axisLine={false}
            tick={{ fill: '#8e9bb0', fontSize: 11 }}
          />

          <YAxis
            tickLine={false}
            axisLine={false}
            tick={{ fill: '#8e9bb0', fontSize: 10 }}
            tickFormatter={value =>
              value >= 100000
                ? `₹${(value / 100000).toFixed(1)}L`
                : value >= 1000
                  ? `₹${Math.round(value / 1000)}k`
                  : `₹${value}`
            }
          />

          <Tooltip
            formatter={value => [`₹${money(value)}`, 'Sales']}
            labelFormatter={label => `Month: ${label}`}
            contentStyle={{
              background: '#111d2e',
              border: '1px solid #30415b',
              borderRadius: 10,
              color: '#eef4ff'
            }}
          />

          <Line
            type="monotone"
            dataKey="sales"
            stroke="#6fa8ff"
            strokeWidth={3}
            dot={{
              r: 4,
              fill: '#6fa8ff',
              stroke: '#111d2e',
              strokeWidth: 2
            }}
            activeDot={{
              r: 7,
              fill: '#a8d1ff',
              stroke: '#fff',
              strokeWidth: 2
            }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

function Metric({ icon: Icon, label, value, note, tone }) {
  return (
    <div className="metric-card">
      <div className={`metric-icon ${tone}`}>
        <Icon size={18} />
      </div>

      <div className="metric-label">{label}</div>
      <div className="metric-value">{value ?? '—'}</div>
      <div className="metric-note">{note}</div>
    </div>
  );
}

function PanelTitle({ title, subtitle }) {
  return (
    <div className="panel-title">
      <h3>{title}</h3>
      <p>{subtitle}</p>
    </div>
  );
}

function DataTable({ rows }) {
  if (!rows?.length) {
    return <div className="empty-note">No rows to display.</div>;
  }

  const columns = Object.keys(rows[0]);

  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            {columns.map(column => (
              <th key={column}>{column}</th>
            ))}
          </tr>
        </thead>

        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>
              {columns.map(column => (
                <td key={column}>
                  {row[column] === null || row[column] === undefined
                    ? <span className="missing">Missing</span>
                    : String(row[column])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function HealthRow({ label, value, total, tone }) {
  const percentage = Math.min(
    100,
    total ? value / total * 100 : 0
  );

  return (
    <div className="health-row">
      <div className="health-label">
        <span>{label}</span>
        <b>{value}</b>
      </div>

      <div className="progress">
        <i
          className={tone}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}

function Toggle({ label, detail, checked, onChange }) {
  return (
    <label className="toggle-row">
      <span className="toggle-copy">
        <b>{label}</b>
        <small>{detail}</small>
      </span>

      <input
        type="checkbox"
        checked={checked}
        onChange={event => onChange(event.target.checked)}
      />

      <span className="switch" />
    </label>
  );
}

function EmptyChart({ text }) {
  return (
    <div className="empty-chart">
      <BarChart3 size={27} />
      <span>{text}</span>
    </div>
  );
}

function ExportCard({ icon: Icon, title, detail, button, onClick }) {
  return (
    <div className="export-card">
      <div className="export-card-icon">
        <Icon size={22} />
      </div>

      <h3>{title}</h3>
      <p>{detail}</p>

      <button className="btn btn-primary" onClick={onClick}>
        <ArrowDownToLine size={16} />
        {button}
      </button>
    </div>
  );
}

export default App;
