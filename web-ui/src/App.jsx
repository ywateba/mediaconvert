import React, { useState, useEffect } from 'react';
import { 
  LayoutDashboard, PlusCircle, Activity, Settings as SettingsIcon, 
  Play, CheckCircle2, Loader2, Cpu, Zap, Globe, FileAudio, Folder, 
  ChevronRight, HardDrive, Check, X, FileCheck, FolderPlus
} from 'lucide-react';

const API_BASE = 'http://localhost:8000';

function App() {
  const [view, setView] = useState('dashboard');
  const [jobs, setJobs] = useState([]);
  const [history, setHistory] = useState([]);
  const [config, setConfig] = useState(null);
  const [settings, setSettings] = useState({ default_dest_folder: '' });
  
  // Browser state
  const [browser, setBrowser] = useState({ 
    path: 'E:\\apps\\mediaconvert', 
    items: [], 
    visible: false, 
    mode: 'files', // 'files' or 'folder'
    targetField: 'input_files' 
  });
  
  const [formData, setFormData] = useState({
    job_type: 'video-to-video',
    preset: 'youtube-high',
    input_files: [],
    dest_folder: '',
    use_gpu: true,
    transcribe: true,
    language: 'en',
    transcriber: 'whisper',
    whisper_model: 'base',
    mms_model: 'facebook/mms-1b-all'
  });

  useEffect(() => {
    fetchConfig();
    fetchJobs();
    fetchSettings();
    const interval = setInterval(fetchJobs, 3000);
    return () => clearInterval(interval);
  }, []);

  const fetchConfig = async () => {
    try {
      const res = await fetch(`${API_BASE}/config`);
      const data = await res.json();
      setConfig(data);
    } catch (e) { console.error(e); }
  };

  const fetchJobs = async () => {
    try {
      const res = await fetch(`${API_BASE}/jobs`);
      setJobs(await res.json());
    } catch (e) { console.error(e); }
  };

  const fetchHistory = async () => {
    try {
      const res = await fetch(`${API_BASE}/history`);
      const data = await res.json();
      setHistory(data.reverse());
    } catch (e) { console.error(e); }
  };

  const fetchSettings = async () => {
    try {
      const res = await fetch(`${API_BASE}/settings`);
      const data = await res.json();
      setSettings(data);
      if (!formData.dest_folder) {
        setFormData(prev => ({ ...prev, dest_folder: data.default_dest_folder }));
      }
    } catch (e) { console.error(e); }
  };

  const saveSettings = async () => {
    try {
      await fetch(`${API_BASE}/settings`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(settings)
      });
      alert("Settings saved!");
    } catch (e) { alert(e.message); }
  };

  const openBrowser = async (path, mode, targetField) => {
    try {
      const res = await fetch(`${API_BASE}/files/browse?path=${encodeURIComponent(path)}`);
      const data = await res.json();
      setBrowser({ 
        ...browser, 
        items: data.items, 
        path: data.current_path, 
        visible: true, 
        mode, 
        targetField 
      });
    } catch (e) { console.error(e); }
  };

  const handleJobTypeChange = (val) => {
    const firstPreset = config?.presets[val]?.[0] || '';
    setFormData({ ...formData, job_type: val, preset: firstPreset });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const res = await fetch(`${API_BASE}/jobs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(formData)
      });
      if (res.ok) {
        setView('dashboard');
        fetchJobs();
      }
    } catch (e) { alert(e.message); }
  };

  const toggleFile = (filePath) => {
    if (browser.mode === 'folder') {
      setFormData({ ...formData, [browser.targetField]: filePath });
      setBrowser({ ...browser, visible: false });
      return;
    }
    setFormData(prev => {
      const exists = prev.input_files.includes(filePath);
      return {
        ...prev,
        input_files: exists ? prev.input_files.filter(f => f !== filePath) : [...prev.input_files, filePath]
      };
    });
  };

  const renderContent = () => {
    if (view === 'dashboard') {
      return (
        <div className="animate-fade">
          <div className="jobs-grid">
            {jobs.length === 0 ? (
              <div className="card" style={{ gridColumn: '1 / -1', textAlign: 'center', padding: '4rem' }}>
                <Loader2 size={48} className="animate-spin" style={{ margin: '0 auto 1rem', color: 'var(--text-secondary)' }} />
                <p style={{ color: 'var(--text-secondary)' }}>No active jobs.</p>
              </div>
            ) : (
              jobs.map(job => (
                <div key={job.id} className="card job-card">
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '1rem' }}>
                    <span className={`badge badge-${job.status}`}>{job.status}</span>
                    <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>ID: {job.id.slice(0,8)}</span>
                  </div>
                  <h3 style={{fontSize: '1rem', marginBottom: '0.5rem'}}>{job.params.job_type}</h3>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{job.params.input_files.length} items • {job.params.preset}</div>
                </div>
              ))
            )}
          </div>
        </div>
      );
    }

    if (view === 'history') {
      return (
        <div className="animate-fade">
          <div className="card" style={{ padding: '0', overflow: 'hidden' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead style={{ background: 'rgba(255,255,255,0.02)', borderBottom: '1px solid var(--border-color)' }}>
                <tr>
                  <th style={{ padding: '1rem', textAlign: 'left' }}>Input / Time</th>
                  <th style={{ padding: '1rem', textAlign: 'left' }}>Operation</th>
                  <th style={{ padding: '1rem', textAlign: 'left' }}>Outputs</th>
                </tr>
              </thead>
              <tbody>
                {history.map((item, idx) => (
                  <tr key={idx} style={{ borderBottom: '1px solid var(--border-color)' }}>
                    <td style={{ padding: '1rem' }}>
                      <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>{item.input.split(/[\\/]/).pop()}</div>
                      <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>{new Date(item.timestamp).toLocaleString()}</div>
                    </td>
                    <td style={{ padding: '1rem' }}>
                      <span className="badge badge-processing" style={{ background: 'rgba(129, 140, 248, 0.15)', color: 'var(--accent-color)' }}>{item.operation}</span>
                    </td>
                    <td style={{ padding: '1rem' }}>
                      {item.outputs.map((out, i) => (
                        <div key={i} style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.2rem' }}>
                          <FileCheck size={12} color="#4ade80" /> {out.split(/[\\/]/).pop()}
                        </div>
                      ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      );
    }

    if (view === 'settings') {
      return (
        <div className="animate-fade" style={{ maxWidth: '700px' }}>
          <div className="card">
            <h2 style={{ marginBottom: '1.5rem' }}>Global App Settings</h2>
            <div className="form-group">
              <label className="form-label">Default Destination Folder</label>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                <input type="text" value={settings.default_dest_folder} onChange={e => setSettings({...settings, default_dest_folder: e.target.value})} style={{ flex: 1 }} />
                <button className="btn" onClick={() => openBrowser(settings.default_dest_folder || 'C:\\', 'folder', 'default_dest_folder')} style={{ padding: '0.5rem 1rem' }}><Folder size={18}/></button>
              </div>
            </div>
            <button className="btn" onClick={saveSettings} style={{ marginTop: '1rem' }}>Save Configuration</button>
          </div>
        </div>
      );
    }

    return (
      <div className="animate-fade" style={{ maxWidth: '1000px' }}>
        <form className="card" onSubmit={handleSubmit}>
          <div style={{ display: 'grid', gridTemplateColumns: '1.5fr 1fr', gap: '3rem' }}>
            <div>
              <div className="form-group">
                <label className="form-label" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  Input Files ({formData.input_files.length})
                  <button type="button" onClick={() => openBrowser(browser.path, 'files', 'input_files')} className="btn" style={{ fontSize: '0.75rem', padding: '0.4rem 0.8rem', background: 'var(--surface-color)' }}>
                    <PlusCircle size={14}/> Add Files
                  </button>
                </label>
                <div style={{ background: 'rgba(0,0,0,0.2)', borderRadius: '12px', minHeight: '120px', padding: '1rem', border: '1px solid var(--border-color)', marginTop: '0.5rem' }}>
                  {formData.input_files.length === 0 ? (
                    <div style={{ color: 'var(--text-secondary)', textAlign: 'center', marginTop: '2rem' }}>No media selected.</div>
                  ) : (
                    formData.input_files.map(f => (
                      <div key={f} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'rgba(255,255,255,0.04)', padding: '0.6rem 1rem', borderRadius: '8px', marginBottom: '0.5rem', fontSize: '0.85rem' }}>
                        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: '400px' }}>{f.split(/[\\/]/).pop()}</span>
                        <X size={16} style={{ cursor: 'pointer', color: '#f87171' }} onClick={() => toggleFile(f)} />
                      </div>
                    ))
                  )}
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Destination Folder</label>
                <div style={{ display: 'flex', gap: '0.5rem' }}>
                  <input type="text" value={formData.dest_folder} onChange={e => setFormData({...formData, dest_folder: e.target.value})} style={{ flex: 1 }} />
                  <button type="button" className="btn" onClick={() => openBrowser(formData.dest_folder || 'C:\\', 'folder', 'dest_folder')} style={{ padding: '0.5rem 1rem', background: 'var(--surface-color)' }}>
                    <Folder size={18}/>
                  </button>
                </div>
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              <div className="form-group">
                <label className="form-label">Operation Mode</label>
                <select value={formData.job_type} onChange={e => handleJobTypeChange(e.target.value)}>
                  {config?.job_types.map(t => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
              
              <div className="form-group">
                <label className="form-label">Processing Preset</label>
                <select value={formData.preset} onChange={e => setFormData({...formData, preset: e.target.value})}>
                  {config?.presets[formData.job_type]?.map(p => <option key={p} value={p}>{p}</option>)}
                </select>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', marginTop: '1rem' }}>
                <div>
                  <label className="form-label">Transcription</label>
                  <button type="button" className={`nav-item ${formData.transcribe ? 'active' : ''}`} onClick={() => setFormData({...formData, transcribe: !formData.transcribe})} style={{ width: '100%', justifyContent: 'center' }}>
                    {formData.transcribe ? <Check size={16}/> : <X size={16}/>} AI Text
                  </button>
                </div>
                <div>
                  <label className="form-label">Acceleration</label>
                  <button type="button" className={`nav-item ${formData.use_gpu ? 'active' : ''}`} onClick={() => setFormData({...formData, use_gpu: !formData.use_gpu})} style={{ width: '100%', justifyContent: 'center' }}>
                    <Zap size={16} color={formData.use_gpu ? 'var(--primary-color)' : 'gray'}/> GPU
                  </button>
                </div>
              </div>

              <button type="submit" className="btn" style={{ marginTop: 'auto', padding: '1.25rem', fontSize: '1.1rem' }} disabled={formData.input_files.length === 0}>
                <Play size={22} /> Start Pipeline
              </button>
            </div>
          </div>
        </form>

        {browser.visible && (
          <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.85)', backdropFilter: 'blur(8px)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000 }}>
            <div className="card" style={{ width: '700px', height: '80vh', display: 'flex', flexDirection: 'column', border: '1px solid var(--primary-color)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '1.5rem', alignItems: 'center' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                  {browser.mode === 'folder' ? <Folder size={24} color="var(--primary-color)"/> : <FileAudio size={24} color="var(--primary-color)"/>}
                  <h2 style={{ fontSize: '1.25rem' }}>Select {browser.mode === 'folder' ? 'Destination Folder' : 'Media Files'}</h2>
                </div>
                <X size={24} onClick={() => setBrowser({ ...browser, visible: false })} style={{ cursor: 'pointer' }} />
              </div>
              
              <div style={{ background: 'rgba(255,255,255,0.05)', padding: '0.75rem 1rem', borderRadius: '12px', fontSize: '0.85rem', marginBottom: '1.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <HardDrive size={16}/> {browser.path}
              </div>

              <div style={{ flex: 1, overflowY: 'auto', border: '1px solid var(--border-color)', borderRadius: '12px', padding: '0.5rem' }}>
                <div 
                  style={{ padding: '0.75rem 1rem', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.75rem', borderRadius: '8px' }} 
                  className="nav-item-hover"
                  onClick={() => openBrowser(browser.path.split(/[\\/]/).slice(0, -1).join('\\') || 'C:\\', browser.mode, browser.targetField)}
                >
                  <ChevronRight size={18} style={{ transform: 'rotate(180deg)' }}/> [Parent Directory]
                </div>
                
                {browser.items.map(item => (
                  <div 
                    key={item.path} 
                    style={{ 
                      display: 'flex', 
                      alignItems: 'center', 
                      justifyContent: 'space-between', 
                      padding: '0.75rem 1rem', 
                      cursor: 'pointer', 
                      borderRadius: '8px',
                      background: formData.input_files.includes(item.path) || (browser.mode === 'folder' && browser.path === item.path) ? 'rgba(34, 211, 238, 0.1)' : 'transparent'
                    }} 
                    className="nav-item-hover"
                  >
                    {item.is_dir ? (
                      <div onClick={() => openBrowser(item.path, browser.mode, browser.targetField)} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flex: 1 }}>
                        <Folder size={18} color="var(--primary-color)" /> <span>{item.name}</span>
                        {browser.mode === 'folder' && (
                          <button 
                            className="btn" 
                            style={{ marginLeft: 'auto', padding: '0.25rem 0.5rem', fontSize: '0.7rem' }}
                            onClick={(e) => { e.stopPropagation(); toggleFile(item.path); }}
                          >Select Folder</button>
                        )}
                      </div>
                    ) : (
                      browser.mode === 'files' && (
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flex: 1 }} onClick={() => toggleFile(item.path)}>
                          <FileAudio size={18} color={formData.input_files.includes(item.path) ? '#4ade80' : 'var(--text-secondary)'} /> 
                          <span style={{ color: formData.input_files.includes(item.path) ? '#4ade80' : 'inherit' }}>{item.name}</span>
                          {formData.input_files.includes(item.path) && <Check size={16} color="#4ade80" style={{ marginLeft: 'auto' }} />}
                        </div>
                      )
                    )}
                  </div>
                ))}
              </div>
              
              <div style={{ marginTop: '1.5rem', display: 'flex', gap: '1rem' }}>
                {browser.mode === 'folder' && (
                  <button className="btn" style={{ flex: 1 }} onClick={() => toggleFile(browser.path)}>
                    Select Current Folder: "{browser.path.split(/[\\/]/).pop()}"
                  </button>
                )}
                <button className="btn" style={{ flex: browser.mode === 'folder' ? 0.3 : 1, background: 'var(--surface-color)' }} onClick={() => setBrowser({ ...browser, visible: false })}>Close</button>
              </div>
            </div>
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="app-container">
      <aside className="sidebar">
        <div className="logo" style={{ cursor: 'pointer' }} onClick={() => setView('dashboard')}>MediaConvert AI</div>
        <nav className="nav-links">
          <div className={`nav-item ${view === 'dashboard' ? 'active' : ''}`} onClick={() => setView('dashboard')}><LayoutDashboard size={20} /> Dashboard</div>
          <div className={`nav-item ${view === 'new-job' ? 'active' : ''}`} onClick={() => setView('new-job')}><PlusCircle size={20} /> New Job</div>
          <div className={`nav-item ${view === 'history' ? 'active' : ''}`} onClick={() => setView('history')}><CheckCircle2 size={20} /> Audit Log</div>
          <div className={`nav-item ${view === 'settings' ? 'active' : ''}`} onClick={() => setView('settings')}><SettingsIcon size={20} /> Settings</div>
        </nav>
      </aside>
      <main className="main-content">
        <header className="header">
          <h1>{view === 'dashboard' ? 'Live Status' : view === 'history' ? 'Processing Audit' : view === 'settings' ? 'System Settings' : 'Create Pipeline Job'}</h1>
        </header>
        {renderContent()}
      </main>
    </div>
  );
}

export default App;
