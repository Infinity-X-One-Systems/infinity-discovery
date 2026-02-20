import {
  Activity,
  CheckCircle,
  AlertCircle,
  Clock,
  Loader2,
} from 'lucide-react';
import { AgentStatus } from '@/lib/types';
import clsx from 'clsx';

interface AgentStatusCardProps {
  agent: AgentStatus;
}

const STATUS_CONFIG = {
  running: {
    label: 'Running',
    badge: 'badge-blue',
    dot: 'bg-blue-400 animate-pulse',
    icon: <Loader2 size={14} className="text-blue-400 animate-spin" />,
  },
  idle: {
    label: 'Idle',
    badge: 'badge-green',
    dot: 'bg-emerald-400',
    icon: <CheckCircle size={14} className="text-emerald-400" />,
  },
  error: {
    label: 'Error',
    badge: 'badge-red',
    dot: 'bg-red-400',
    icon: <AlertCircle size={14} className="text-red-400" />,
  },
  stopped: {
    label: 'Stopped',
    badge: 'badge-yellow',
    dot: 'bg-gray-400',
    icon: <Clock size={14} className="text-gray-400" />,
  },
};

export default function AgentStatusCard({ agent }: AgentStatusCardProps) {
  const config = STATUS_CONFIG[agent.status] ?? STATUS_CONFIG.idle;
  const successRate =
    agent.successCount + agent.failureCount > 0
      ? Math.round((agent.successCount / (agent.successCount + agent.failureCount)) * 100)
      : 100;

  return (
    <div
      className={clsx(
        'card border transition-all',
        agent.status === 'running' && 'border-discovery-blue-light/30 bg-blue-950/10',
        agent.status === 'error' && 'border-red-800/50 bg-red-950/10',
        agent.status === 'idle' && 'border-discovery-border',
        agent.status === 'stopped' && 'border-discovery-border opacity-60',
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className={clsx('w-2 h-2 rounded-full flex-shrink-0 mt-0.5', config.dot)} />
          <div className="min-w-0">
            <p className="font-semibold text-white text-sm truncate">{agent.name}</p>
            <p className="text-xs text-gray-500 font-mono mt-0.5">{agent.id}</p>
          </div>
        </div>
        <span className={`badge ${config.badge} flex-shrink-0 gap-1`}>
          {config.icon}
          {config.label}
        </span>
      </div>

      {/* Current task */}
      {agent.currentTask && (
        <div className="mt-3 px-3 py-2 bg-discovery-navy rounded-lg border border-discovery-border">
          <p className="text-xs text-gray-400 flex items-center gap-1.5">
            <Activity size={11} className="text-blue-400" />
            {agent.currentTask}
          </p>
        </div>
      )}

      {/* Stats row */}
      <div className="mt-3 grid grid-cols-3 gap-2">
        <div className="text-center px-2 py-1.5 bg-discovery-navy rounded-lg">
          <p className="text-xs text-gray-500">Queue</p>
          <p className="text-sm font-bold text-white">{agent.queueDepth}</p>
        </div>
        <div className="text-center px-2 py-1.5 bg-discovery-navy rounded-lg">
          <p className="text-xs text-gray-500">Success</p>
          <p className="text-sm font-bold text-emerald-400">{agent.successCount}</p>
        </div>
        <div className="text-center px-2 py-1.5 bg-discovery-navy rounded-lg">
          <p className="text-xs text-gray-500">Errors</p>
          <p className={clsx('text-sm font-bold', agent.failureCount > 0 ? 'text-red-400' : 'text-gray-400')}>
            {agent.failureCount}
          </p>
        </div>
      </div>

      {/* Success rate bar */}
      <div className="mt-3">
        <div className="flex justify-between text-xs text-gray-500 mb-1">
          <span>Success rate</span>
          <span className="font-mono">{successRate}%</span>
        </div>
        <div className="w-full bg-discovery-muted rounded-full h-1.5">
          <div
            className={clsx(
              'h-1.5 rounded-full transition-all',
              successRate >= 95 ? 'bg-emerald-500' : successRate >= 80 ? 'bg-amber-500' : 'bg-red-500',
            )}
            style={{ width: `${successRate}%` }}
          />
        </div>
      </div>

      {/* Last active */}
      <p className="text-xs text-gray-600 mt-2 flex items-center gap-1">
        <Clock size={10} />
        Last active: {new Date(agent.lastActive).toLocaleTimeString()}
      </p>
    </div>
  );
}
