import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';
import logo from './testagent-logo/logo.svg';

const API = import.meta.env.VITE_API_URL || '';
const PAGES = {
  run: {
    id: 'run',
    icon: '▶',
    name: 'Case 执行',
    title: '运行测试用例',
    description: '上传 YAML 文件，启动 Agent 执行并查看结果。',
  },
  init: {
    id: 'init',
    icon: '⚙',
    name: '系统设置',
    title: '系统设置',
    description: '智能体系统相关设置',
  },
};

function App() {
  const [page, setPage] = useState('run');
  const [connected, setConnected] = useState(false);
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [results, setResults] = useState(null);

  async function refreshStatus() {
    try {
      const response = await fetch(`${API}/api/v1/status`);
      if (response.ok) {
        setConnected(true);
      } else {
        setConnected(false);
        setNotice('无法连接后端，请确认 FastAPI 已启动。');
      }
    } catch {
      setConnected(false);
      setNotice('无法连接后端，请确认 FastAPI 已启动。');
    }
  }

  useEffect(() => {
    refreshStatus();
  }, []);

  async function initializeSystem() {
    setBusy(true);
    setNotice('');

    try {
      const response = await fetch(`${API}/api/v1/initialization`, {
        method: 'POST',
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail);

      setNotice(data.message);
      await refreshStatus();
    } catch (error) {
      setNotice(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function executeCases() {
    if (!file) return;

    setBusy(true);
    setNotice('');
    setResults(null);

    try {
      const form = new FormData();
      form.append('file', file);

      const response = await fetch(`${API}/api/v1/case-runs`, {
        method: 'POST',
        body: form,
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail);

      setResults(data.results);
      setNotice(`执行完成 · ${data.count} 个 case`);
    } catch (error) {
      setNotice(error.message);
    } finally {
      setBusy(false);
    }
  }

  const currentPage = PAGES[page] || PAGES.run;
  const isRunPage = page === 'run';

  return (
    <div className="shell">
      <aside>
        <div className="brand">
          <img className="logo" src={logo} alt="TestAgent logo"/>
          <div>
            <b>Test Agent</b>
            <small>QA AUTOMATION</small>
          </div>
        </div>

        <div className="navlabel">工作区</div>
        {Object.values(PAGES).map((item) => (
          <button
            key={item.id}
            className={page === item.id ? 'active' : ''}
            onClick={() => setPage(item.id)}
          >
            {item.icon}　{item.name}
          </button>
        ))}

        <div className="sidefoot">
          <i className={`dot ${connected ? 'ready' : 'disconnected'}`} />
          {connected ? '系统已就绪' : '未连接到后端服务'}
        </div>
      </aside>

      <main>
        <header>
          <div>
            <div className="crumb">
              控制台　/　{currentPage.name}
            </div>
            <h1>{currentPage.title}</h1>
            <p>{currentPage.description}</p>
          </div>
        </header>

        {isRunPage ? (
          <>
            <section className="card">
              <div className="sect">
                <div>
                  <h2>上传 Case 文件</h2>
                  <p>选择包含测试用例的 YAML 文件</p>
                </div>
                <small>YAML · 最大 2 MB</small>
              </div>

              <label className="drop">
                <span className="up">↑</span>
                <b>{file ? file.name : '点击选择或拖放 YAML 文件'}</b>
                <small>
                  {file
                    ? `${(file.size / 1024).toFixed(1)} KB · 已上传`
                    : '支持 .yaml 和 .yml 格式'}
                </small>
                <input
                  type="file"
                  accept=".yaml,.yml"
                  onChange={(event) => setFile(event.target.files?.[0] || null)}
                />
              </label>

              <div className="actions">
                <button
                  className="primary"
                  disabled={!file || !connected || busy}
                  onClick={executeCases}
                >
                  {busy ? '正在执行…' : '执行 Cases　→'}
                </button>
              </div>
            </section>

            {results && (
              <section className="card result">
                <h2>执行结果</h2>
                {results.map((result, index) => (
                  <pre key={index}>{JSON.stringify(result, null, 2)}</pre>
                ))}
              </section>
            )}
          </>
        ) : (
          <section className="card init">
            <div className="icon">✳</div>
            <h2>准备运行环境</h2>
            <p>根据项目根目录的 config.ini 生成配置结构文件。</p>
            <button
              className="primary"
              disabled={busy}
              onClick={initializeSystem}
            >
              {busy ? '正在初始化…' : '开始初始化　→'}
            </button>
          </section>
        )}

        {notice && <div className="notice">{notice}</div>}
        <footer>TestAgent · Case 驱动测试自动化</footer>
      </main>
    </div>
  );
}

createRoot(document.getElementById('root')).render(<App />);
