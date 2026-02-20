'use client';

import { useState } from 'react';
import {
  Shield,
  AlertTriangle,
  CheckCircle,
  XCircle,
  Power,
  Eye,
  RefreshCw,
} from 'lucide-react';
import { GovernanceLog } from '@/lib/types';

const MOCK_LOGS: GovernanceLog[] = [
  { id: '1', timestamp: new Date(Date.now() - 300000).toISOString(), event: 'TAP Validation passed', agent: 'tap_validator', result: 'pass', details: 'All 5 governance checks passed. Risk within acceptable thresholds.' },
  { id: '2', timestamp: new Date(Date.now() - 900000).toISOString(), event: 'Risk threshold exceeded', agent: 'risk_scoring', result: 'flag', details: 'Entity cluster FTX/SBF exceeded critical risk threshold (95 > 90). Human review requested.' },
  { id: '3', timestamp: new Date(Date.now() - 1800000).toISOString(), event: 'TAP Validation passed', agent: 'tap_validator', result: 'pass', details: 'Report #2 — OpenAI governance. All checks nominal.' },
  { id: '4', timestamp: new Date(Date.now() - 3600000).toISOString(), event: 'Data source integrity check', agent: 'web_search', result: 'pass', details: 'Source provenance verified. No hallucination indicators.' },
  { id: '5', timestamp: new Date(Date.now() - 7200000).toISOString(), event: 'Kill switch test executed', agent: 'system', result: 'pass', details: 'Scheduled kill switch drill completed. All agents stopped within 2.3s.' },
  { id: '6', timestamp: new Date(Date.now() - 86400000).toISOString(), event: 'Agent anomaly detected', agent: 'social_media', result: 'flag', details: 'Unusual data volume spike — 3x normal rate. Investigating.' },
];

const TAP_CHECKS = [
  { id: 'source_provenance', label: 'Source Provenance', status: 'pass', description: 'All data sources verified and logged' },
  { id: 'bias_detection', label: 'Bias Detection', status: 'pass', description: 'No significant bias patterns detected' },
  { id: 'data_freshness', label: 'Data Freshness', status: 'pass', description: 'All sources <48h old' },
  { id: 'risk_calibration', label: 'Risk Score Calibration', status: 'flag', description: '2 scores outside expected distribution' },
  { id: 'hallucination_check', label: 'Hallucination Guard', status: 'pass', description: 'LLM outputs validated against source data' },
];

export default function GovernancePage() {
  const [killSwitchArmed, setKillSwitchArmed] = useState(false);
  const [killSwitchConfirm, setKillSwitchConfirm] = useState(false);

  const handleKillSwitch = () => {
    if (!killSwitchConfirm) {
      setKillSwitchConfirm(true);
      return;
    }
    setKillSwitchArmed(true);
    setKillSwitchConfirm(false);
    // In production, this would call the API
    setTimeout(() => setKillSwitchArmed(false), 5000);
  };

  const passCount = TAP_CHECKS.filter((c) => c.status === 'pass').length;
  const flagCount = TAP_CHECKS.filter((c) => c.status === 'flag').length;

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="section-title flex items-center gap-2">
            <Shield size={22} className="text-discovery-gold-bright" />
            Governance Dashboard
          </h1>
          <p className="section-subtitle">
            TAP Protocol compliance, validation results, and safety controls
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className={`badge ${flagCount === 0 ? 'badge-green' : 'badge-yellow'} gap-1`}>
            {flagCount === 0 ? (
              <><CheckCircle size={10} /> All systems compliant</>
            ) : (
              <><AlertTriangle size={10} /> {flagCount} flag(s) active</>
            )}
          </span>
        </div>
      </div>

      {/* TAP Protocol status */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="card space-y-4">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <Shield size={16} className="text-discovery-blue-bright" />
            TAP Protocol Status
          </h2>
          <div className="flex items-center gap-4 p-3 rounded-lg bg-discovery-navy border border-discovery-border">
            <div className="text-center">
              <p className="text-2xl font-bold text-emerald-400">{passCount}</p>
              <p className="text-xs text-gray-500">Passed</p>
            </div>
            <div className="text-center">
              <p className="text-2xl font-bold text-amber-400">{flagCount}</p>
              <p className="text-xs text-gray-500">Flagged</p>
            </div>
            <div className="flex-1">
              <div className="w-full bg-discovery-muted rounded-full h-2">
                <div
                  className="bg-emerald-500 h-2 rounded-full"
                  style={{ width: `${(passCount / TAP_CHECKS.length) * 100}%` }}
                />
              </div>
              <p className="text-xs text-gray-500 mt-1">
                {Math.round((passCount / TAP_CHECKS.length) * 100)}% compliance
              </p>
            </div>
          </div>
          <div className="space-y-2">
            {TAP_CHECKS.map((check) => (
              <div
                key={check.id}
                className="flex items-start gap-3 p-3 rounded-lg bg-discovery-navy border border-discovery-border"
              >
                {check.status === 'pass' ? (
                  <CheckCircle size={15} className="text-emerald-400 mt-0.5 flex-shrink-0" />
                ) : (
                  <AlertTriangle size={15} className="text-amber-400 mt-0.5 flex-shrink-0" />
                )}
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-gray-200">{check.label}</p>
                  <p className="text-xs text-gray-500">{check.description}</p>
                </div>
                <span className={`badge text-xs ${check.status === 'pass' ? 'badge-green' : 'badge-yellow'}`}>
                  {check.status}
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* Kill switch & risk flags */}
        <div className="space-y-4">
          {/* Kill switch */}
          <div className="card border-red-900/50">
            <h2 className="text-base font-semibold text-white flex items-center gap-2 mb-2">
              <Power size={16} className="text-red-400" />
              Emergency Kill Switch
            </h2>
            <p className="text-xs text-gray-400 mb-4">
              Immediately halts all running agents and queues all pending tasks. Use only in
              emergencies.
            </p>
            {killSwitchArmed ? (
              <div className="flex items-center gap-2 p-3 bg-red-950/40 border border-red-700/50 rounded-lg">
                <XCircle size={16} className="text-red-400" />
                <p className="text-sm text-red-300 font-medium">
                  KILL SWITCH ACTIVATED — All agents halted
                </p>
              </div>
            ) : (
              <button
                onClick={handleKillSwitch}
                className={`w-full py-2.5 rounded-lg font-semibold text-sm transition-all flex items-center justify-center gap-2 ${
                  killSwitchConfirm
                    ? 'bg-red-600 hover:bg-red-500 text-white border border-red-400 animate-pulse'
                    : 'bg-red-950/50 hover:bg-red-900/50 text-red-400 border border-red-900/50'
                }`}
              >
                <Power size={16} />
                {killSwitchConfirm ? 'Click Again to CONFIRM Kill' : 'Activate Kill Switch'}
              </button>
            )}
            {killSwitchConfirm && (
              <button
                onClick={() => setKillSwitchConfirm(false)}
                className="w-full mt-2 text-xs text-gray-500 hover:text-gray-300 py-1"
              >
                Cancel
              </button>
            )}
          </div>

          {/* Recent risk flags */}
          <div className="card">
            <h2 className="text-base font-semibold text-white flex items-center gap-2 mb-3">
              <AlertTriangle size={16} className="text-amber-400" />
              Active Risk Flags
            </h2>
            <div className="space-y-2">
              {[
                { label: 'FTX entity cluster exceeds critical threshold', level: 'critical', time: '15m ago' },
                { label: 'Risk score calibration anomaly detected', level: 'high', time: '1h ago' },
                { label: 'Sentiment API rate limit reached', level: 'medium', time: '2h ago' },
              ].map((flag, i) => (
                <div
                  key={i}
                  className="flex items-start gap-3 p-3 rounded-lg bg-discovery-navy border border-discovery-border"
                >
                  <span
                    className={`w-2 h-2 rounded-full mt-1.5 flex-shrink-0 ${
                      flag.level === 'critical'
                        ? 'bg-red-400'
                        : flag.level === 'high'
                        ? 'bg-orange-400'
                        : 'bg-amber-400'
                    }`}
                  />
                  <div className="flex-1">
                    <p className="text-xs text-gray-300">{flag.label}</p>
                  </div>
                  <span className="text-xs text-gray-500 flex-shrink-0">{flag.time}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Audit Log */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <Eye size={16} className="text-discovery-teal" />
            Governance Audit Log
          </h2>
          <button className="btn-secondary py-1 px-3 text-xs">
            <RefreshCw size={12} />
            Refresh
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-xs text-gray-500 uppercase tracking-wider border-b border-discovery-border">
                <th className="text-left py-2 pr-4">Time</th>
                <th className="text-left py-2 pr-4">Event</th>
                <th className="text-left py-2 pr-4">Agent</th>
                <th className="text-left py-2 pr-4">Result</th>
                <th className="text-left py-2">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-discovery-border/50">
              {MOCK_LOGS.map((log) => (
                <tr key={log.id} className="hover:bg-discovery-navy/50 transition-colors">
                  <td className="py-2.5 pr-4 text-xs text-gray-500 font-mono whitespace-nowrap">
                    {new Date(log.timestamp).toLocaleTimeString()}
                  </td>
                  <td className="py-2.5 pr-4 text-gray-300">{log.event}</td>
                  <td className="py-2.5 pr-4">
                    <span className="badge badge-blue text-xs">{log.agent}</span>
                  </td>
                  <td className="py-2.5 pr-4">
                    {log.result === 'pass' ? (
                      <span className="badge badge-green">pass</span>
                    ) : (
                      <span className="badge badge-yellow">flag</span>
                    )}
                  </td>
                  <td className="py-2.5 text-xs text-gray-500 max-w-xs truncate">
                    {log.details}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
