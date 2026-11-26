import React, { useState } from 'react';
import {
  Globe, Shield, CheckCircle2, XCircle, RefreshCw, Zap,
  ExternalLink, Bug, Terminal, Lock, ChevronDown, ChevronUp, Code
} from 'lucide-react';

const ATTACK_OPTIONS = [
  {
    id: 0,
    name: 'Reconnaissance',
    desc: 'Port & service discovery scan',
    icon: Globe,
    tech: 'T1046',
    endpoint: '/status',
    cve: 'CWE-200'
  },
  {
    id: 1,
    name: 'Credential Leak',
    desc: 'Dump unauthenticated database',
    icon: Bug,
    tech: 'T1552',
    endpoint: '/api/users',
    cve: 'CWE-200'
  },
  {
    id: 2,
    name: 'Password Spray',
    desc: 'Brute-force common passwords',
    icon: Lock,
    tech: 'T1110.003',
    endpoint: '/login',
    cve: 'CWE-521'
  },
  {
    id: 3,
    name: 'SQL Injection',
    desc: "Auth bypass via admin'-- payload",
    icon: Zap,
    tech: 'T1190',
    endpoint: '/login',
    cve: 'CWE-89'
  },
  {
    id: 4,
    name: 'File Upload RCE',
    desc: 'Upload PHP webshell payload',
    icon: Terminal,
    tech: 'T1190',
    endpoint: '/upload',
    cve: 'CWE-434'
  },
  {
    id: 5,
    name: 'Lateral Move',
    desc: 'Harvested credentials reuse',
    icon: Shield,
    tech: 'T1021',
    endpoint: '/login (Admin pivot)',
    cve: 'CWE-798'
  },
];

export default function TargetController({ sim }) {
  const {
    targetUrl, targetAlive, targetLoading,
    updateTarget, executeManualAttack
  } = sim;

  const [inputUrl, setInputUrl] = useState(targetUrl || 'http://localhost:8888');
  const [activeAttackId, setActiveAttackId] = useState(null);
  const [lastResult, setLastResult] = useState(null);
  const [showSolution, setShowSolution] = useState(true);
  const [isPatched, setIsPatched] = useState(false);
  const [patchLoading, setPatchLoading] = useState(false);

  // Check patch status on mount
  React.useEffect(() => {
    fetch('http://localhost:5000/api/patch-target')
      .then(res => res.json())
      .then(data => { if (data.patched !== undefined) setIsPatched(data.patched); })
      .catch(() => {});
  }, []);

  const handleUpdate = async (e) => {
    if (e) e.preventDefault();
    const res = await updateTarget(inputUrl);
    setLastResult(null);
  };

  const handleTogglePatch = async () => {
    setPatchLoading(true);
    try {
      const res = await fetch('http://localhost:5000/api/patch-target', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ patched: !isPatched })
      });
      const data = await res.json();
      setIsPatched(Boolean(data.patched));
      setLastResult(null);
    } catch {
      setIsPatched(!isPatched);
    } finally {
      setPatchLoading(false);
    }
  };

  const handleRunManual = async (actionId) => {
    setActiveAttackId(actionId);
    setLastResult(null);
    const res = await executeManualAttack(actionId, inputUrl);
    setLastResult(res);
    setActiveAttackId(null);
  };

  return (
    <div className="glass-panel p-4 flex flex-col gap-4 border border-[var(--c-border-glow)] shadow-lg">
      {/* ── Top Bar: Target Configuration & Auto-Resolve ── */}
      <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-3 pb-3 border-b border-[var(--c-border)]">
        <div className="flex items-center gap-2">
          <div className="p-2 rounded-lg bg-[rgba(59,130,246,0.1)] text-[var(--c-cyan)]">
            <Globe size={18} />
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h3 className="text-sm font-bold text-[var(--c-text)]">
                Target System:
              </h3>
              <span className={`inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded-full font-mono font-medium ${
                targetAlive
                  ? 'bg-emerald-950/80 text-emerald-400 border border-emerald-500/30'
                  : 'bg-rose-950/80 text-rose-400 border border-rose-500/30'
              }`}>
                {targetAlive ? (
                  <>
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                    Online
                  </>
                ) : (
                  <>
                    <XCircle size={10} />
                    Unreachable
                  </>
                )}
              </span>

              {/* Status: Vulnerable vs Patched */}
              <span className={`inline-flex items-center gap-1 text-[11px] px-2.5 py-0.5 rounded-full font-mono font-bold ${
                isPatched
                  ? 'bg-blue-950 text-blue-300 border border-blue-500/40'
                  : 'bg-amber-950/80 text-amber-300 border border-amber-500/40'
              }`}>
                <Shield size={11} className={isPatched ? 'text-blue-400' : 'text-amber-400'} />
                {isPatched ? '🛡️ RESOLVED (Mitigations Active)' : '⚠️ VULNERABLE (Unpatched)'}
              </span>
            </div>
            <p className="text-[11px] text-[var(--c-text-dim)] mt-0.5">
              Live automated vulnerability testing &amp; remediation verification against target web application
            </p>
          </div>
        </div>

        {/* Target URL Form & Auto-Resolve Toggle */}
        <div className="flex items-center gap-2 w-full lg:w-auto flex-wrap">
          <form onSubmit={handleUpdate} className="flex items-center gap-2 flex-1 lg:flex-none">
            <input
              type="text"
              value={inputUrl}
              onChange={(e) => setInputUrl(e.target.value)}
              placeholder="http://localhost:8888"
              className="w-full lg:w-56 bg-[var(--c-bg)] border border-[var(--c-border)] rounded-md px-3 py-1.5 text-xs text-[var(--c-text)] font-mono focus:outline-none focus:border-[var(--c-cyan)]"
            />
            <button
              type="submit"
              disabled={targetLoading}
              className="btn-ghost text-xs py-1.5 px-2.5 flex items-center gap-1"
              title="Update target URL"
            >
              {targetLoading ? <RefreshCw size={12} className="animate-spin" /> : <RefreshCw size={12} />}
              Connect
            </button>
          </form>

          {/* 🛡️ Auto-Resolve Button */}
          <button
            onClick={handleTogglePatch}
            disabled={patchLoading}
            className={`text-xs py-1.5 px-3 rounded-md font-bold flex items-center gap-1.5 transition-all shadow-md ${
              isPatched
                ? 'bg-amber-900/60 hover:bg-amber-800/80 text-amber-200 border border-amber-600/50'
                : 'bg-emerald-600 hover:bg-emerald-500 text-white border border-emerald-400 shadow-emerald-900/40'
            }`}
            title="Automatically resolve all vulnerabilities on target"
          >
            {patchLoading ? (
              <RefreshCw size={13} className="animate-spin" />
            ) : (
              <Shield size={13} />
            )}
            {isPatched ? '↩ Revert to Vulnerable' : '🛡️ Auto-Resolve (Apply Patches)'}
          </button>

          <a
            href={inputUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="btn-ghost text-xs py-1.5 px-2 flex items-center gap-1 text-[var(--c-cyan)]"
            title="Open target in new tab"
          >
            <ExternalLink size={12} />
          </a>
        </div>
      </div>

      {/* ── Attack Actions Grid ── */}
      <div>
        <div className="flex items-center justify-between mb-2">
          <p className="text-[11px] font-mono uppercase tracking-wider text-[var(--c-cyan-dim)] flex items-center gap-1.5">
            <Zap size={12} className="text-[var(--c-yellow)]" />
            Manual Attack &amp; Vulnerability Testing Actions
          </p>
          <span className="text-[10px] text-[var(--c-text-dim)]">
            Click any action to send live HTTP payload to target
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
          {ATTACK_OPTIONS.map((atk) => {
            const Icon = atk.icon;
            const isRunning = activeAttackId === atk.id;
            return (
              <button
                key={atk.id}
                onClick={() => handleRunManual(atk.id)}
                disabled={targetLoading}
                className={`p-2.5 rounded-lg border text-left transition-all duration-200 flex flex-col justify-between ${
                  activeAttackId === atk.id
                    ? 'border-[var(--c-cyan)] bg-[rgba(59,130,246,0.15)] ring-1 ring-[var(--c-cyan)]'
                    : 'border-[var(--c-border)] bg-[rgba(15,23,42,0.4)] hover:border-[var(--c-cyan)] hover:bg-[rgba(59,130,246,0.06)]'
                }`}
              >
                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[rgba(255,255,255,0.05)] text-[var(--c-yellow)]">
                      {atk.tech}
                    </span>
                    {isRunning ? (
                      <RefreshCw size={12} className="text-[var(--c-cyan)] animate-spin" />
                    ) : (
                      <Icon size={12} className="text-[var(--c-text-dim)]" />
                    )}
                  </div>
                  <h4 className="text-xs font-semibold text-[var(--c-text)] truncate">{atk.name}</h4>
                  <p className="text-[10px] text-[var(--c-text-dim)] line-clamp-1 mt-0.5">{atk.desc}</p>
                </div>
                <div className="mt-2 pt-1 border-t border-[rgba(255,255,255,0.05)] flex items-center justify-between">
                  <span className="text-[9px] font-mono text-[var(--c-cyan)] truncate">{atk.endpoint}</span>
                  <span className="text-[9px] font-bold text-[var(--c-green)]">TEST →</span>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* ── Attack Result & Solution Card ── */}
      {lastResult && (
        <div className="animate-slide-in rounded-lg border border-[var(--c-border)] bg-[rgba(10,15,30,0.85)] p-3 flex flex-col gap-2.5">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-start gap-2.5">
              {lastResult.success ? (
                <div className="p-1 rounded bg-emerald-500/20 text-emerald-400 mt-0.5">
                  <CheckCircle2 size={16} />
                </div>
              ) : (
                <div className="p-1 rounded bg-rose-500/20 text-rose-400 mt-0.5">
                  <XCircle size={16} />
                </div>
              )}
              <div>
                <div className="flex items-center gap-2">
                  <span className={`text-xs font-bold ${lastResult.success ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {lastResult.success ? 'EXPLOIT SUCCESSFUL' : 'EXPLOIT FAILED'}
                  </span>
                  {lastResult.mitre?.technique_id && (
                    <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[rgba(255,255,255,0.08)] text-[var(--c-yellow)]">
                      {lastResult.mitre.technique_id} - {lastResult.mitre.tactic}
                    </span>
                  )}
                  <span className="text-[10px] font-mono text-[var(--c-cyan)]">
                    Reward: {lastResult.reward > 0 ? `+${lastResult.reward}` : lastResult.reward}
                  </span>
                </div>
                <p className="text-xs text-[var(--c-text)] mt-1 font-mono leading-relaxed bg-[rgba(0,0,0,0.3)] p-2 rounded border border-[rgba(255,255,255,0.05)]">
                  {lastResult.message}
                </p>
              </div>
            </div>

            <button
              onClick={() => setShowSolution(!showSolution)}
              className="btn-ghost text-xs py-1 px-2 flex items-center gap-1 self-start whitespace-nowrap text-[var(--c-cyan)]"
            >
              <Code size={12} />
              {showSolution ? 'Hide Solution' : 'View Solution'}
              {showSolution ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
            </button>
          </div>

          {/* Solution & Mitigation Patch */}
          {showSolution && lastResult.mitre?.mitigation && (
            <div className="mt-1 pt-2.5 border-t border-[rgba(255,255,255,0.08)] bg-[rgba(16,185,129,0.04)] p-3 rounded-lg border border-emerald-500/20">
              <div className="flex items-center gap-1.5 text-xs font-bold text-emerald-400 mb-1">
                <Shield size={13} />
                <span>SOLVE / MITIGATION RECOMMENDATION:</span>
                <span className="font-mono text-[10px] px-1.5 py-0.2 rounded bg-emerald-950 text-emerald-300">
                  {lastResult.mitre.mitigation_id}
                </span>
              </div>
              <p className="text-xs text-[var(--c-text)] leading-relaxed">
                {lastResult.mitre.mitigation}
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
