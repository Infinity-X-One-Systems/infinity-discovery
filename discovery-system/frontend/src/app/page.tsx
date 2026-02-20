'use client';

import { useState } from 'react';
import Link from 'next/link';
import {
  Search,
  FileText,
  TrendingUp,
  Bell,
  Clock,
  ArrowRight,
  Zap,
  Globe,
} from 'lucide-react';
import StatsCard from '@/components/StatsCard';
import SearchBar from '@/components/SearchBar';
import ReportCard from '@/components/ReportCard';
import { Report } from '@/lib/types';

const MOCK_STATS = [
  { label: 'Total Searches', value: '1,284', delta: '+12%', icon: 'search', color: 'blue' as const },
  { label: 'Reports Generated', value: '347', delta: '+8%', icon: 'file', color: 'purple' as const },
  { label: 'Entities Found', value: '24,891', delta: '+31%', icon: 'globe', color: 'teal' as const },
  { label: 'Active Alerts', value: '7', delta: '-2', icon: 'bell', color: 'gold' as const },
];

const MOCK_RECENT: Report[] = [
  {
    id: '1',
    query: 'Climate change mitigation technologies 2024',
    status: 'completed',
    riskScore: 28,
    entityCount: 64,
    createdAt: new Date(Date.now() - 3600000).toISOString(),
    summary: 'Multiple emerging technologies identified with high adoption likelihood.',
  },
  {
    id: '2',
    query: 'Global supply chain disruption risk assessment',
    status: 'completed',
    riskScore: 61,
    entityCount: 37,
    createdAt: new Date(Date.now() - 7200000).toISOString(),
    summary: 'Elevated risk in semiconductor and rare-earth supply chains.',
  },
  {
    id: '3',
    query: 'Quantum computing patent landscape analysis',
    status: 'running',
    riskScore: 0,
    entityCount: 0,
    createdAt: new Date(Date.now() - 900000).toISOString(),
    summary: '',
  },
];

export default function DashboardPage() {
  const [searchValue, setSearchValue] = useState('');

  return (
    <div className="max-w-7xl mx-auto space-y-8">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-3xl font-bold text-white flex items-center gap-3">
            <span className="text-discovery-gold-bright">∞</span>
            Infinity Discovery
          </h1>
          <p className="text-gray-400 mt-1">
            Universal AI-powered intelligence &amp; discovery platform
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className="flex items-center gap-1.5 text-xs text-emerald-400">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            All systems operational
          </span>
        </div>
      </div>

      {/* Search */}
      <div className="card bg-gradient-to-br from-discovery-navy to-discovery-surface border-discovery-blue/40">
        <p className="text-sm text-gray-400 mb-3 font-medium uppercase tracking-wider">
          New Discovery
        </p>
        <SearchBar
          value={searchValue}
          onChange={setSearchValue}
          placeholder="Enter subject, company, event, or topic to investigate..."
        />
        <div className="flex gap-2 mt-3">
          {['Climate tech', 'Supply chain risk', 'Quantum computing', 'Gene therapy'].map((s) => (
            <button
              key={s}
              onClick={() => setSearchValue(s)}
              className="text-xs px-3 py-1 rounded-full bg-discovery-muted border border-discovery-border
                         text-gray-400 hover:text-gray-200 hover:border-discovery-blue-light transition-all"
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {MOCK_STATS.map((stat) => (
          <StatsCard key={stat.label} {...stat} />
        ))}
      </div>

      {/* Main content grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Recent Discoveries */}
        <div className="lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-white flex items-center gap-2">
              <Clock size={18} className="text-discovery-blue-bright" />
              Recent Discoveries
            </h2>
            <Link
              href="/reports"
              className="text-sm text-discovery-blue-bright hover:text-blue-300 flex items-center gap-1"
            >
              View all <ArrowRight size={14} />
            </Link>
          </div>
          <div className="space-y-3">
            {MOCK_RECENT.map((report) => (
              <ReportCard key={report.id} report={report} />
            ))}
          </div>
        </div>

        {/* Quick Actions + System Status */}
        <div className="space-y-4">
          <div className="card">
            <h2 className="text-base font-semibold text-white mb-4 flex items-center gap-2">
              <Zap size={16} className="text-discovery-gold-bright" />
              Quick Actions
            </h2>
            <div className="space-y-2">
              <Link href="/discovery" className="btn-primary w-full justify-center">
                <Search size={16} />
                Run New Discovery
              </Link>
              <Link href="/reports" className="btn-secondary w-full justify-center">
                <FileText size={16} />
                Browse Reports
              </Link>
              <Link href="/graph" className="btn-secondary w-full justify-center">
                <Globe size={16} />
                Knowledge Graph
              </Link>
              <Link href="/agents" className="btn-secondary w-full justify-center">
                <TrendingUp size={16} />
                Agent Monitor
              </Link>
            </div>
          </div>

          <div className="card">
            <h2 className="text-base font-semibold text-white mb-4 flex items-center gap-2">
              <Bell size={16} className="text-red-400" />
              Active Alerts
            </h2>
            <div className="space-y-3">
              {[
                { msg: 'High entity density in quantum computing cluster', level: 'high' },
                { msg: 'TAP Protocol threshold exceeded on risk score', level: 'medium' },
                { msg: 'New relationship: WHO → mRNA vaccine patents', level: 'info' },
              ].map((alert, i) => (
                <div
                  key={i}
                  className="flex items-start gap-2.5 p-2.5 rounded-lg bg-discovery-navy border border-discovery-border"
                >
                  <span
                    className={`mt-0.5 w-2 h-2 rounded-full flex-shrink-0 ${
                      alert.level === 'high'
                        ? 'bg-red-400'
                        : alert.level === 'medium'
                        ? 'bg-amber-400'
                        : 'bg-blue-400'
                    }`}
                  />
                  <p className="text-xs text-gray-300">{alert.msg}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
