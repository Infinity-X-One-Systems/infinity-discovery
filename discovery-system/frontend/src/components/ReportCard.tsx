import Link from 'next/link';
import { Clock, AlertTriangle, Users, ArrowRight, Loader2, XCircle } from 'lucide-react';
import { Report } from '@/lib/types';
import clsx from 'clsx';

interface ReportCardProps {
  report: Report;
  showLink?: boolean;
}

export default function ReportCard({ report, showLink }: ReportCardProps) {
  const riskColor =
    report.riskScore >= 70
      ? 'text-red-400'
      : report.riskScore >= 40
      ? 'text-amber-400'
      : 'text-emerald-400';

  const riskBg =
    report.riskScore >= 70
      ? 'bg-red-950/30 border-red-900/40'
      : report.riskScore >= 40
      ? 'bg-amber-950/30 border-amber-900/40'
      : 'bg-emerald-950/30 border-emerald-900/40';

  return (
    <div
      className={clsx(
        'card border transition-all hover:border-discovery-blue-light/40 hover:shadow-glow-blue group',
        report.status === 'failed' && 'opacity-70',
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <p className="font-semibold text-white truncate group-hover:text-blue-300 transition-colors">
            {report.query}
          </p>
          <div className="flex items-center gap-3 mt-1.5">
            <span className="flex items-center gap-1 text-xs text-gray-500">
              <Clock size={11} />
              {new Date(report.createdAt).toLocaleDateString()}
            </span>
            {report.status === 'running' && (
              <span className="flex items-center gap-1 text-xs text-blue-400">
                <Loader2 size={11} className="animate-spin" />
                Running
              </span>
            )}
            {report.status === 'failed' && (
              <span className="flex items-center gap-1 text-xs text-red-400">
                <XCircle size={11} />
                Failed
              </span>
            )}
            {report.status === 'completed' && report.entityCount > 0 && (
              <span className="flex items-center gap-1 text-xs text-gray-500">
                <Users size={11} />
                {report.entityCount} entities
              </span>
            )}
          </div>
          {report.summary && (
            <p className="text-xs text-gray-400 mt-2 line-clamp-2 leading-relaxed">
              {report.summary}
            </p>
          )}
        </div>

        {report.status === 'completed' && report.riskScore > 0 && (
          <div
            className={clsx(
              'flex-shrink-0 px-3 py-2 rounded-lg border text-center min-w-[60px]',
              riskBg,
            )}
          >
            <div className="flex items-center justify-center gap-1">
              <AlertTriangle size={11} className={riskColor} />
              <span className={clsx('text-lg font-bold font-mono', riskColor)}>
                {report.riskScore}
              </span>
            </div>
            <p className="text-xs text-gray-500">risk</p>
          </div>
        )}
      </div>

      {showLink && report.status === 'completed' && (
        <Link
          href={`/reports/${report.id}`}
          className="mt-3 flex items-center gap-1 text-xs text-discovery-blue-bright hover:text-blue-300 transition-colors"
        >
          View full report <ArrowRight size={11} />
        </Link>
      )}
    </div>
  );
}
