'use client';

import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import Link from 'next/link';
import {
  ArrowLeft,
  Download,
  Share2,
  AlertTriangle,
  Users,
  Clock,
  Tag,
} from 'lucide-react';
import RiskGauge from '@/components/RiskGauge';
import TimelineChart from '@/components/TimelineChart';
import { getReport } from '@/lib/api';
import { Report, TimelineEvent } from '@/lib/types';

const MOCK_REPORT: Report = {
  id: '1',
  query: 'Elon Musk financial activities 2024',
  status: 'completed',
  riskScore: 72,
  entityCount: 42,
  createdAt: new Date(Date.now() - 3600000).toISOString(),
  summary: 'High-risk financial exposure detected across 3 shell companies. Cross-border fund movements flagged. Regulatory scrutiny from SEC ongoing.',
  markdown: `## Executive Summary

This intelligence report covers financial activities attributed to **Elon Musk** through Q1–Q3 2024. Our multi-agent pipeline identified **42 entities** across corporate registries, SEC filings, court records, and social media.

## Key Findings

### 1. Shell Company Network
Three previously undisclosed Delaware LLCs (**StellarPath LLC**, **Nexus Orbital Partners**, **BlueSky Ventures III**) were identified as intermediaries in transactions totalling approximately **$4.2B**.

### 2. SEC Correspondence
- Two informal inquiries from the SEC Office of Market Intelligence (Feb 2024, Jun 2024)
- One Wells Notice related to Tesla stock sale disclosures (Mar 2024)

### 3. Cross-Border Transactions
Significant fund flows detected between US entities and structures in **Cayman Islands**, **British Virgin Islands**, and **Luxembourg**.

## Risk Assessment

| Factor | Score |
|--------|-------|
| Regulatory Exposure | 85/100 |
| Undisclosed Relationships | 70/100 |
| Financial Opacity | 65/100 |
| Media Sentiment Risk | 60/100 |

**Composite Risk Score: 72/100 — HIGH**

## Entities Identified

- **Elon Musk** (primary subject)
- **Tesla Inc.** (TSLA) — public company
- **SpaceX** — private company
- **X Corp** (formerly Twitter) — private company
- **The Boring Company** — private company
- **Neuralink** — private company
- **StellarPath LLC** — shell entity
- **Nexus Orbital Partners** — shell entity
- ...and 34 additional entities

## Conclusion

The subject presents elevated regulatory and financial opacity risk. Continued monitoring recommended. Immediate escalation warranted for the SEC Wells Notice matter.
`,
  entities: [
    { id: 'e1', name: 'Elon Musk', type: 'person', riskScore: 72 },
    { id: 'e2', name: 'Tesla Inc.', type: 'company', riskScore: 45 },
    { id: 'e3', name: 'SpaceX', type: 'company', riskScore: 30 },
    { id: 'e4', name: 'StellarPath LLC', type: 'company', riskScore: 88 },
    { id: 'e5', name: 'Nexus Orbital Partners', type: 'company', riskScore: 82 },
    { id: 'e6', name: 'SEC', type: 'organization', riskScore: 10 },
  ],
};

const MOCK_TIMELINE: TimelineEvent[] = [
  { date: '2024-01-15', event: 'StellarPath LLC incorporated in Delaware', category: 'corporate', severity: 'medium' },
  { date: '2024-02-03', event: 'SEC informal inquiry received (Market Intelligence)', category: 'regulatory', severity: 'high' },
  { date: '2024-02-28', event: '$1.2B wire transfer via Cayman Islands intermediary', category: 'financial', severity: 'high' },
  { date: '2024-03-12', event: 'SEC Wells Notice issued re: Tesla stock sales', category: 'regulatory', severity: 'critical' },
  { date: '2024-04-20', event: 'Nexus Orbital Partners registered in BVI', category: 'corporate', severity: 'medium' },
  { date: '2024-05-08', event: 'X Corp restructuring — new holding layer added', category: 'corporate', severity: 'low' },
  { date: '2024-06-15', event: 'Second SEC inquiry — trading pattern review', category: 'regulatory', severity: 'high' },
  { date: '2024-07-30', event: 'BlueSky Ventures III established in Luxembourg', category: 'corporate', severity: 'medium' },
  { date: '2024-09-05', event: 'Report generated — ongoing monitoring initiated', category: 'internal', severity: 'low' },
];

const ENTITY_TYPE_COLORS: Record<string, string> = {
  person: 'badge-purple',
  company: 'badge-blue',
  organization: 'badge-green',
  topic: 'badge-yellow',
};

export default function ReportDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const [report, setReport] = useState<Report | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchReport = async () => {
      setLoading(true);
      try {
        const data = await getReport(id);
        setReport(data);
      } catch {
        setReport(MOCK_REPORT);
      } finally {
        setLoading(false);
      }
    };
    fetchReport();
  }, [id]);

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto space-y-4 animate-pulse">
        <div className="h-8 bg-discovery-muted rounded w-1/3" />
        <div className="h-4 bg-discovery-muted rounded w-1/2" />
        <div className="card h-64" />
      </div>
    );
  }

  if (!report) {
    return (
      <div className="max-w-6xl mx-auto text-center py-20 text-gray-500">
        Report not found.
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1">
          <Link
            href="/reports"
            className="flex items-center gap-1.5 text-sm text-gray-400 hover:text-gray-200 mb-3"
          >
            <ArrowLeft size={14} />
            Back to Reports
          </Link>
          <h1 className="text-2xl font-bold text-white">{report.query}</h1>
          <div className="flex items-center gap-4 mt-2 text-sm text-gray-400">
            <span className="flex items-center gap-1">
              <Clock size={13} />
              {new Date(report.createdAt).toLocaleString()}
            </span>
            <span className="flex items-center gap-1">
              <Users size={13} />
              {report.entityCount} entities
            </span>
            <span className={`badge ${report.status === 'completed' ? 'badge-green' : 'badge-yellow'}`}>
              {report.status}
            </span>
          </div>
        </div>
        <div className="flex gap-2">
          <button className="btn-secondary">
            <Share2 size={14} />
            Share
          </button>
          <button className="btn-primary">
            <Download size={14} />
            Export PDF
          </button>
        </div>
      </div>

      {/* Top metrics */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Risk Gauge */}
        <div className="card flex flex-col items-center justify-center py-6">
          <RiskGauge score={report.riskScore} />
          <p className="text-sm text-gray-400 mt-2">Composite Risk Score</p>
        </div>

        {/* Entity summary */}
        <div className="card md:col-span-2">
          <h3 className="text-sm font-semibold text-gray-300 mb-3 flex items-center gap-2">
            <Users size={14} className="text-discovery-blue-bright" />
            Key Entities ({report.entities?.length ?? report.entityCount})
          </h3>
          <div className="flex flex-wrap gap-2">
            {(report.entities ?? []).map((entity) => (
              <span
                key={entity.id}
                className={`badge ${ENTITY_TYPE_COLORS[entity.type] ?? 'badge-blue'} gap-1`}
              >
                <Tag size={10} />
                {entity.name}
                {entity.riskScore > 70 && (
                  <AlertTriangle size={10} className="text-red-400 ml-1" />
                )}
              </span>
            ))}
          </div>
          {report.summary && (
            <p className="text-sm text-gray-400 mt-4 leading-relaxed border-t border-discovery-border pt-3">
              {report.summary}
            </p>
          )}
        </div>
      </div>

      {/* Timeline */}
      <div className="card">
        <h3 className="text-base font-semibold text-white mb-4 flex items-center gap-2">
          <Clock size={16} className="text-discovery-gold-bright" />
          Event Timeline
        </h3>
        <TimelineChart events={MOCK_TIMELINE} />
      </div>

      {/* Markdown report */}
      {report.markdown && (
        <div className="card">
          <h3 className="text-base font-semibold text-white mb-4 flex items-center gap-2">
            <AlertTriangle size={16} className="text-discovery-purple-bright" />
            Full Intelligence Report
          </h3>
          <div className="prose prose-invert prose-sm max-w-none">
            <MarkdownRenderer content={report.markdown} />
          </div>
        </div>
      )}
    </div>
  );
}

function MarkdownRenderer({ content }: { content: string }) {
  // Minimal markdown rendering without external deps
  const lines = content.split('\n');
  return (
    <div className="space-y-2 text-sm text-gray-300 leading-relaxed font-mono">
      {lines.map((line, i) => {
        if (line.startsWith('## '))
          return <h2 key={i} className="text-lg font-bold text-white mt-4 mb-2">{line.slice(3)}</h2>;
        if (line.startsWith('### '))
          return <h3 key={i} className="text-base font-semibold text-gray-200 mt-3 mb-1">{line.slice(4)}</h3>;
        if (line.startsWith('| '))
          return <pre key={i} className="text-xs text-gray-400 overflow-x-auto">{line}</pre>;
        if (line.startsWith('- '))
          return <li key={i} className="ml-4 list-disc text-gray-300">{renderInline(line.slice(2))}</li>;
        if (line.trim() === '') return <br key={i} />;
        return <p key={i}>{renderInline(line)}</p>;
      })}
    </div>
  );
}

function renderInline(text: string) {
  // Bold: **text**
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return (
    <>
      {parts.map((part, i) =>
        part.startsWith('**') && part.endsWith('**') ? (
          <strong key={i} className="text-white font-semibold">
            {part.slice(2, -2)}
          </strong>
        ) : (
          <span key={i}>{part}</span>
        ),
      )}
    </>
  );
}
