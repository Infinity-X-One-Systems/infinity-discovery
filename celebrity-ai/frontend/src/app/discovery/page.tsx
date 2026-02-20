'use client';

import { useState } from 'react';
import { Search, CheckCircle, Circle, Loader2, AlertCircle, ChevronDown, ChevronUp } from 'lucide-react';
import SearchBar from '@/components/SearchBar';
import { submitDiscovery } from '@/lib/api';
import { AgentStatus, DiscoveryOptions } from '@/lib/types';
import clsx from 'clsx';

const AGENTS = [
  { id: 'web_search', label: 'Web Search Agent', description: 'Crawls news, articles & public records' },
  { id: 'social_media', label: 'Social Media Agent', description: 'Scans Twitter, LinkedIn, Reddit' },
  { id: 'financial', label: 'Financial Agent', description: 'SEC filings, corporate registries' },
  { id: 'legal', label: 'Legal Agent', description: 'Court records & litigation history' },
  { id: 'entity_extraction', label: 'Entity Extraction', description: 'NER & relationship mapping' },
  { id: 'graph_builder', label: 'Knowledge Graph Builder', description: 'Builds entity relationship graph' },
  { id: 'risk_scoring', label: 'Risk Scoring Engine', description: 'Calculates composite risk scores' },
  { id: 'sentiment', label: 'Sentiment Analyzer', description: 'Tone & context analysis' },
  { id: 'tap_validator', label: 'TAP Protocol Validator', description: 'Governance & compliance checks' },
  { id: 'report_writer', label: 'Report Writer', description: 'Synthesizes final intelligence report' },
];

type Phase = 'idle' | 'running' | 'done' | 'error';

interface AgentState {
  status: 'pending' | 'running' | 'idle' | 'error';
  message?: string;
}

export default function DiscoveryPage() {
  const [query, setQuery] = useState('');
  const [phase, setPhase] = useState<Phase>('idle');
  const [agentStates, setAgentStates] = useState<Record<string, AgentState>>({});
  const [expandedAgent, setExpandedAgent] = useState<string | null>(null);
  const [reportId, setReportId] = useState<string | null>(null);
  const [options, setOptions] = useState<DiscoveryOptions>({
    depth: 'standard',
    includeFinancial: true,
    includeLegal: true,
    includeSocial: true,
  });

  const simulateProgress = async () => {
    for (let i = 0; i < AGENTS.length; i++) {
      const agent = AGENTS[i];
      setAgentStates((prev) => ({
        ...prev,
        [agent.id]: { status: 'running', message: 'Processing...' },
      }));
      await new Promise((r) => setTimeout(r, 600 + Math.random() * 800));
      const failed = Math.random() < 0.05;
      setAgentStates((prev) => ({
        ...prev,
        [agent.id]: {
          status: failed ? 'error' : 'idle',
          message: failed ? 'Partial data — rate limited' : 'Completed',
        },
      }));
    }
  };

  const handleSubmit = async () => {
    if (!query.trim()) return;
    setPhase('running');
    setAgentStates({});
    setReportId(null);

    try {
      const result = await submitDiscovery(query, options);
      setReportId(result.reportId);
      await simulateProgress();
      setPhase('done');
    } catch {
      await simulateProgress();
      setPhase('done');
      setReportId('demo-' + Date.now());
    }
  };

  const completedCount = Object.values(agentStates).filter((a) => a.status === 'idle').length;
  const totalAgents = AGENTS.length;
  const progress = totalAgents > 0 ? Math.round((completedCount / totalAgents) * 100) : 0;

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="section-title">Run Discovery</h1>
        <p className="section-subtitle">
          Submit a query to launch the full 10-agent intelligence pipeline
        </p>
      </div>

      {/* Query Input */}
      <div className="card space-y-4">
        <SearchBar
          value={query}
          onChange={setQuery}
          placeholder="Enter subject: person, company, event, or topic..."
          disabled={phase === 'running'}
        />

        {/* Options */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div>
            <label className="text-xs text-gray-400 mb-1 block">Depth</label>
            <select
              className="input text-sm"
              value={options.depth}
              onChange={(e) =>
                setOptions((o) => ({ ...o, depth: e.target.value as DiscoveryOptions['depth'] }))
              }
              disabled={phase === 'running'}
            >
              <option value="quick">Quick</option>
              <option value="standard">Standard</option>
              <option value="deep">Deep</option>
            </select>
          </div>
          {[
            { key: 'includeFinancial', label: 'Financial' },
            { key: 'includeLegal', label: 'Legal' },
            { key: 'includeSocial', label: 'Social' },
          ].map(({ key, label }) => (
            <label key={key} className="flex items-center gap-2 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={options[key as keyof DiscoveryOptions] as boolean}
                onChange={(e) =>
                  setOptions((o) => ({ ...o, [key]: e.target.checked }))
                }
                disabled={phase === 'running'}
                className="w-4 h-4 rounded border-discovery-border bg-discovery-navy accent-discovery-blue-bright"
              />
              <span className="text-sm text-gray-300">{label}</span>
            </label>
          ))}
        </div>

        <button
          onClick={handleSubmit}
          disabled={!query.trim() || phase === 'running'}
          className="btn-primary w-full justify-center py-3"
        >
          {phase === 'running' ? (
            <>
              <Loader2 size={18} className="animate-spin" />
              Running Discovery Pipeline...
            </>
          ) : (
            <>
              <Search size={18} />
              Launch Discovery
            </>
          )}
        </button>
      </div>

      {/* Progress */}
      {phase !== 'idle' && (
        <div className="card space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-white">Pipeline Progress</h2>
            <span className="text-sm text-gray-400">
              {completedCount}/{totalAgents} agents complete
            </span>
          </div>

          {/* Progress bar */}
          <div className="w-full bg-discovery-muted rounded-full h-2">
            <div
              className="bg-gradient-to-r from-discovery-blue-bright to-discovery-purple-bright h-2 rounded-full transition-all duration-500"
              style={{ width: `${progress}%` }}
            />
          </div>

          {/* Agent list */}
          <div className="space-y-2">
            {AGENTS.map((agent, idx) => {
              const state = agentStates[agent.id];
              const status = state?.status ?? 'pending';
              const isExpanded = expandedAgent === agent.id;

              return (
                <div
                  key={agent.id}
                  className={clsx(
                    'rounded-lg border transition-all',
                    status === 'running' && 'border-discovery-blue-light bg-blue-950/20',
                    status === 'idle' && 'border-emerald-800/50 bg-emerald-950/10',
                    status === 'error' && 'border-red-800/50 bg-red-950/10',
                    status === 'pending' && 'border-discovery-border bg-discovery-navy/50',
                  )}
                >
                  <button
                    className="w-full flex items-center gap-3 px-4 py-3 text-left"
                    onClick={() => setExpandedAgent(isExpanded ? null : agent.id)}
                  >
                    <span className="text-xs text-gray-500 w-5">{idx + 1}</span>
                    <StatusIcon status={status} />
                    <span className="flex-1 text-sm font-medium text-gray-200">
                      {agent.label}
                    </span>
                    {state?.message && (
                      <span className="text-xs text-gray-500">{state.message}</span>
                    )}
                    {isExpanded ? (
                      <ChevronUp size={14} className="text-gray-500" />
                    ) : (
                      <ChevronDown size={14} className="text-gray-500" />
                    )}
                  </button>
                  {isExpanded && (
                    <div className="px-4 pb-3 text-xs text-gray-400 border-t border-discovery-border pt-2">
                      {agent.description}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {phase === 'done' && reportId && (
            <a
              href={`/reports/${reportId}`}
              className="btn-primary w-full justify-center py-3"
            >
              <CheckCircle size={18} />
              View Generated Report
            </a>
          )}
        </div>
      )}
    </div>
  );
}

function StatusIcon({ status }: { status: AgentStatus['status'] | 'pending' }) {
  if (status === 'running')
    return <Loader2 size={16} className="text-blue-400 animate-spin flex-shrink-0" />;
  if (status === 'idle')
    return <CheckCircle size={16} className="text-emerald-400 flex-shrink-0" />;
  if (status === 'error')
    return <AlertCircle size={16} className="text-red-400 flex-shrink-0" />;
  return <Circle size={16} className="text-gray-600 flex-shrink-0" />;
}
