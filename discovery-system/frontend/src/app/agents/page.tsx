'use client';

import { useEffect, useState } from 'react';
import { RefreshCw, Activity, CheckCircle, AlertCircle, Clock } from 'lucide-react';
import AgentStatusCard from '@/components/AgentStatus';
import { getAgentStatuses } from '@/lib/api';
import { AgentStatus } from '@/lib/types';

const DEFAULT_AGENTS: AgentStatus[] = [
  { id: 'web_search', name: 'Web Search Agent', status: 'idle', queueDepth: 0, successCount: 412, failureCount: 8, currentTask: null, lastActive: new Date(Date.now() - 120000).toISOString() },
  { id: 'social_media', name: 'Social Media Agent', status: 'idle', queueDepth: 2, successCount: 387, failureCount: 14, currentTask: null, lastActive: new Date(Date.now() - 300000).toISOString() },
  { id: 'financial', name: 'Financial Agent', status: 'running', queueDepth: 1, successCount: 298, failureCount: 5, currentTask: 'Fetching SEC EDGAR filings for Tesla Inc.', lastActive: new Date().toISOString() },
  { id: 'legal', name: 'Legal Agent', status: 'idle', queueDepth: 0, successCount: 201, failureCount: 11, currentTask: null, lastActive: new Date(Date.now() - 600000).toISOString() },
  { id: 'entity_extraction', name: 'Entity Extraction', status: 'running', queueDepth: 3, successCount: 509, failureCount: 3, currentTask: 'NER pass on 47 documents', lastActive: new Date().toISOString() },
  { id: 'graph_builder', name: 'Graph Builder', status: 'idle', queueDepth: 1, successCount: 156, failureCount: 2, currentTask: null, lastActive: new Date(Date.now() - 900000).toISOString() },
  { id: 'risk_scoring', name: 'Risk Scoring Engine', status: 'idle', queueDepth: 0, successCount: 347, failureCount: 4, currentTask: null, lastActive: new Date(Date.now() - 180000).toISOString() },
  { id: 'sentiment', name: 'Sentiment Analyzer', status: 'error', queueDepth: 5, successCount: 445, failureCount: 22, currentTask: 'Rate limited by external API', lastActive: new Date(Date.now() - 60000).toISOString() },
  { id: 'tap_validator', name: 'TAP Protocol Validator', status: 'idle', queueDepth: 0, successCount: 312, failureCount: 1, currentTask: null, lastActive: new Date(Date.now() - 240000).toISOString() },
  { id: 'report_writer', name: 'Report Writer', status: 'idle', queueDepth: 0, successCount: 347, failureCount: 6, currentTask: null, lastActive: new Date(Date.now() - 360000).toISOString() },
];

export default function AgentsPage() {
  const [agents, setAgents] = useState<AgentStatus[]>(DEFAULT_AGENTS);
  const [loading, setLoading] = useState(false);
  const [lastRefresh, setLastRefresh] = useState(new Date());

  const fetchStatuses = async () => {
    setLoading(true);
    try {
      const data = await getAgentStatuses();
      if (data.length > 0) setAgents(data);
    } catch {
      // Use mock data
    } finally {
      setLoading(false);
      setLastRefresh(new Date());
    }
  };

  useEffect(() => {
    fetchStatuses();
    const interval = setInterval(fetchStatuses, 30000);
    return () => clearInterval(interval);
  }, []);

  const running = agents.filter((a) => a.status === 'running').length;
  const errored = agents.filter((a) => a.status === 'error').length;
  const idle = agents.filter((a) => a.status === 'idle').length;
  const totalSuccess = agents.reduce((sum, a) => sum + a.successCount, 0);
  const totalQueue = agents.reduce((sum, a) => sum + a.queueDepth, 0);

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="section-title flex items-center gap-2">
            <Activity size={22} className="text-discovery-blue-bright" />
            Agent Monitor
          </h1>
          <p className="section-subtitle">
            Real-time status of all 10 intelligence pipeline agents
          </p>
        </div>
        <button onClick={fetchStatuses} disabled={loading} className="btn-secondary">
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          Refresh
        </button>
      </div>

      {/* Summary bar */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {[
          { label: 'Running', value: running, icon: <Activity size={14} />, color: 'text-blue-400' },
          { label: 'Idle', value: idle, icon: <Clock size={14} />, color: 'text-gray-400' },
          { label: 'Errors', value: errored, icon: <AlertCircle size={14} />, color: 'text-red-400' },
          { label: 'Total Success', value: totalSuccess.toLocaleString(), icon: <CheckCircle size={14} />, color: 'text-emerald-400' },
          { label: 'Queue Depth', value: totalQueue, icon: <Activity size={14} />, color: 'text-amber-400' },
        ].map(({ label, value, icon, color }) => (
          <div key={label} className="card py-3">
            <div className={`flex items-center gap-1.5 text-xs ${color} mb-1`}>
              {icon}
              {label}
            </div>
            <p className="text-xl font-bold text-white">{value}</p>
          </div>
        ))}
      </div>

      {/* Agent grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {agents.map((agent) => (
          <AgentStatusCard key={agent.id} agent={agent} />
        ))}
      </div>

      <p className="text-xs text-gray-500 text-right">
        Last refreshed: {lastRefresh.toLocaleTimeString()} · Auto-refresh every 30s
      </p>
    </div>
  );
}
