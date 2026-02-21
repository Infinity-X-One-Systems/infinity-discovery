'use client';

import { useState, useCallback, useRef, useEffect } from 'react';
import { submitDiscovery, getReport } from '@/lib/api';
import { Report, DiscoveryOptions, AgentStatus } from '@/lib/types';

type Phase = 'idle' | 'submitting' | 'running' | 'done' | 'error';

interface AgentState {
  id: string;
  status: AgentStatus['status'] | 'pending';
  message?: string;
}

interface UseDiscoveryReturn {
  phase: Phase;
  query: string;
  setQuery: (q: string) => void;
  options: DiscoveryOptions;
  setOptions: (o: DiscoveryOptions | ((prev: DiscoveryOptions) => DiscoveryOptions)) => void;
  agentStates: AgentState[];
  report: Report | null;
  error: string | null;
  progress: number;
  launch: () => Promise<void>;
  reset: () => void;
}

const DEFAULT_OPTIONS: DiscoveryOptions = {
  depth: 'standard',
  includeFinancial: true,
  includeLegal: true,
  includeSocial: true,
};

const AGENT_IDS = [
  'web_search',
  'social_media',
  'financial',
  'legal',
  'entity_extraction',
  'graph_builder',
  'risk_scoring',
  'sentiment',
  'tap_validator',
  'report_writer',
];

const POLL_INTERVAL = 3000;
const MAX_POLLS = 120;

export function useDiscovery(): UseDiscoveryReturn {
  const [phase, setPhase] = useState<Phase>('idle');
  const [query, setQuery] = useState('');
  const [options, setOptions] = useState<DiscoveryOptions>(DEFAULT_OPTIONS);
  const [agentStates, setAgentStates] = useState<AgentState[]>([]);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);
  const reportIdRef = useRef<string | null>(null);
  const pollCountRef = useRef(0);
  const pollFnRef = useRef<((id: string) => Promise<void>) | null>(null);

  const completedCount = agentStates.filter((a) => a.status === 'idle' || a.status === 'error').length;
  const progress = AGENT_IDS.length > 0 ? Math.round((completedCount / AGENT_IDS.length) * 100) : 0;

  const reset = useCallback(() => {
    setPhase('idle');
    setQuery('');
    setOptions(DEFAULT_OPTIONS);
    setAgentStates([]);
    setReport(null);
    setError(null);
    reportIdRef.current = null;
    pollCountRef.current = 0;
  }, []);

  const pollReport = useCallback(async (id: string) => {
    if (pollCountRef.current >= MAX_POLLS) {
      setPhase('error');
      setError('Discovery timed out after 6 minutes.');
      return;
    }
    pollCountRef.current += 1;

    const scheduleNextPoll = () => {
      setTimeout(() => { if (pollFnRef.current) { void pollFnRef.current(id); } }, POLL_INTERVAL);
    };

    try {
      const result = await getReport(id);

      // Derive agent states from report status
      if (result.status === 'running') {
        const done = Math.floor((pollCountRef.current / MAX_POLLS) * AGENT_IDS.length);
        setAgentStates(
          AGENT_IDS.map((agentId, i) => ({
            id: agentId,
            status: i < done ? 'idle' : i === done ? 'running' : 'pending',
          })),
        );
        scheduleNextPoll();
      } else if (result.status === 'completed') {
        setAgentStates(AGENT_IDS.map((id) => ({ id, status: 'idle' })));
        setReport(result);
        setPhase('done');
      } else {
        setPhase('error');
        setError('Discovery pipeline failed. Please try again.');
      }
    } catch {
      scheduleNextPoll();
    }
  }, []);
  useEffect(() => {
    pollFnRef.current = pollReport;
  }, [pollReport]);

  const launch = useCallback(async () => {
    if (!query.trim() || phase === 'submitting' || phase === 'running') return;

    setPhase('submitting');
    setError(null);
    setReport(null);
    pollCountRef.current = 0;
    setAgentStates(AGENT_IDS.map((id) => ({ id, status: 'pending' })));

    try {
      const result = await submitDiscovery(query, options);
      reportIdRef.current = result.reportId;
      setPhase('running');
      await pollReport(result.reportId);
    } catch (err) {
      setPhase('error');
      setError(err instanceof Error ? err.message : 'Failed to submit discovery request.');
    }
  }, [query, options, phase, pollReport]);

  return {
    phase,
    query,
    setQuery,
    options,
    setOptions,
    agentStates,
    report,
    error,
    progress,
    launch,
    reset,
  };
}
