'use client';

import { useState, useEffect } from 'react';
import { FileText, Search, Filter, SortAsc } from 'lucide-react';
import ReportCard from '@/components/ReportCard';
import { getReports } from '@/lib/api';
import { Report } from '@/lib/types';

const STATUS_OPTIONS = ['all', 'completed', 'running', 'failed'] as const;

const MOCK_REPORTS: Report[] = [
  {
    id: '1',
    query: 'Elon Musk financial activities 2024',
    status: 'completed',
    riskScore: 72,
    entityCount: 42,
    createdAt: new Date(Date.now() - 3600000).toISOString(),
    summary: 'High-risk financial exposure detected across 3 shell companies. Cross-border fund movements flagged.',
  },
  {
    id: '2',
    query: 'OpenAI board governance structure',
    status: 'completed',
    riskScore: 38,
    entityCount: 18,
    createdAt: new Date(Date.now() - 7200000).toISOString(),
    summary: 'Moderate governance risk. Recent board composition changes noted.',
  },
  {
    id: '3',
    query: 'Sam Altman investment portfolio',
    status: 'completed',
    riskScore: 55,
    entityCount: 31,
    createdAt: new Date(Date.now() - 86400000).toISOString(),
    summary: 'Notable concentration in AI infrastructure companies with potential conflicts of interest.',
  },
  {
    id: '4',
    query: 'FTX collapse timeline',
    status: 'completed',
    riskScore: 95,
    entityCount: 87,
    createdAt: new Date(Date.now() - 172800000).toISOString(),
    summary: 'Critical: Extensive fraud network mapped with 87 connected entities across 12 jurisdictions.',
  },
  {
    id: '5',
    query: 'Sequoia Capital portfolio 2024',
    status: 'completed',
    riskScore: 22,
    entityCount: 56,
    createdAt: new Date(Date.now() - 259200000).toISOString(),
    summary: 'Low risk. Standard venture capital activities. Diversified across sectors.',
  },
  {
    id: '6',
    query: 'SoftBank Vision Fund investments',
    status: 'failed',
    riskScore: 0,
    entityCount: 0,
    createdAt: new Date(Date.now() - 345600000).toISOString(),
    summary: 'Pipeline error: rate limit exceeded on financial data source.',
  },
];

export default function ReportsPage() {
  const [reports, setReports] = useState<Report[]>(MOCK_REPORTS);
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState<'date' | 'risk'>('date');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const fetchReports = async () => {
      setLoading(true);
      try {
        const data = await getReports({ status: statusFilter === 'all' ? undefined : statusFilter });
        if (data.length > 0) setReports(data);
      } catch {
        // Use mock data
      } finally {
        setLoading(false);
      }
    };
    fetchReports();
  }, [statusFilter]);

  const filtered = reports
    .filter((r) => statusFilter === 'all' || r.status === statusFilter)
    .filter(
      (r) =>
        !search ||
        r.query.toLowerCase().includes(search.toLowerCase()) ||
        r.summary?.toLowerCase().includes(search.toLowerCase()),
    )
    .sort((a, b) => {
      if (sortBy === 'risk') return b.riskScore - a.riskScore;
      return new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime();
    });

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div>
        <h1 className="section-title flex items-center gap-2">
          <FileText size={22} className="text-discovery-purple-bright" />
          Intelligence Reports
        </h1>
        <p className="section-subtitle">
          {reports.length} reports generated — browse, filter, and analyze
        </p>
      </div>

      {/* Filters */}
      <div className="card flex flex-col sm:flex-row gap-4">
        {/* Search */}
        <div className="relative flex-1">
          <Search
            size={16}
            className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500"
          />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search reports..."
            className="input pl-9"
          />
        </div>

        {/* Status filter */}
        <div className="flex items-center gap-2">
          <Filter size={14} className="text-gray-500 flex-shrink-0" />
          <div className="flex gap-1">
            {STATUS_OPTIONS.map((s) => (
              <button
                key={s}
                onClick={() => setStatusFilter(s)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium capitalize transition-all ${
                  statusFilter === s
                    ? 'bg-discovery-blue-light text-white'
                    : 'bg-discovery-muted text-gray-400 hover:text-gray-200'
                }`}
              >
                {s}
              </button>
            ))}
          </div>
        </div>

        {/* Sort */}
        <div className="flex items-center gap-2">
          <SortAsc size={14} className="text-gray-500 flex-shrink-0" />
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as 'date' | 'risk')}
            className="input py-1.5 text-sm w-auto"
          >
            <option value="date">Sort by Date</option>
            <option value="risk">Sort by Risk</option>
          </select>
        </div>
      </div>

      {/* Results count */}
      <p className="text-sm text-gray-500">
        Showing {filtered.length} of {reports.length} reports
      </p>

      {/* Report grid */}
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="card h-36 animate-pulse bg-discovery-muted" />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <div className="card text-center py-16 text-gray-500">
          <FileText size={40} className="mx-auto mb-3 opacity-30" />
          <p>No reports found matching your filters</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filtered.map((report) => (
            <ReportCard key={report.id} report={report} showLink />
          ))}
        </div>
      )}
    </div>
  );
}
