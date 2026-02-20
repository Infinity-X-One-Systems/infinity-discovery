/**
 * @jest-environment jsdom
 */
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';

// ─── Minimal mocks for Next.js and D3 ─────────────────────────────────────────

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn() }),
  usePathname: () => '/',
}));

jest.mock('next/link', () => {
  const Link = ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  );
  Link.displayName = 'Link';
  return Link;
});

jest.mock('d3', () => ({
  select: () => ({ selectAll: () => ({ remove: jest.fn() }), append: jest.fn(() => ({})), call: jest.fn(), attr: jest.fn() }),
  forceSimulation: () => ({ force: jest.fn().mockReturnThis(), on: jest.fn().mockReturnThis(), stop: jest.fn(), alphaTarget: jest.fn().mockReturnThis(), restart: jest.fn() }),
  forceLink: () => ({ id: jest.fn().mockReturnThis(), distance: jest.fn().mockReturnThis() }),
  forceManyBody: () => ({ strength: jest.fn().mockReturnThis() }),
  forceCenter: jest.fn(),
  forceCollide: () => ({ radius: jest.fn().mockReturnThis() }),
  zoom: () => ({ scaleExtent: jest.fn().mockReturnThis(), on: jest.fn().mockReturnThis(), transform: jest.fn(), scaleBy: jest.fn() }),
  zoomIdentity: {},
  drag: () => ({ on: jest.fn().mockReturnThis() }),
  scaleTime: () => ({ domain: jest.fn().mockReturnThis(), range: jest.fn().mockReturnThis(), call: jest.fn() }),
  axisBottom: () => ({ ticks: jest.fn().mockReturnThis(), tickFormat: jest.fn().mockReturnThis() }),
  timeFormat: () => () => '',
  min: jest.fn(),
  max: jest.fn(),
}));

// ─── Component imports ────────────────────────────────────────────────────────

import StatsCard from '../src/components/StatsCard';
import SearchBar from '../src/components/SearchBar';
import RiskGauge from '../src/components/RiskGauge';
import ReportCard from '../src/components/ReportCard';
import AgentStatusCard from '../src/components/AgentStatus';
import { Report, AgentStatus } from '../src/lib/types';

// ─── StatsCard ────────────────────────────────────────────────────────────────

describe('StatsCard', () => {
  it('renders label and value', () => {
    render(<StatsCard label="Total Searches" value="1,284" icon="search" color="blue" />);
    expect(screen.getByText('Total Searches')).toBeInTheDocument();
    expect(screen.getByText('1,284')).toBeInTheDocument();
  });

  it('renders positive delta with correct styling', () => {
    render(<StatsCard label="Reports" value="347" delta="+8%" icon="file" color="purple" />);
    expect(screen.getByText('+8% vs last week')).toBeInTheDocument();
  });

  it('renders negative delta', () => {
    render(<StatsCard label="Alerts" value="7" delta="-2" icon="bell" color="gold" />);
    expect(screen.getByText('-2 vs last week')).toBeInTheDocument();
  });
});

// ─── SearchBar ────────────────────────────────────────────────────────────────

describe('SearchBar', () => {
  it('renders input with placeholder', () => {
    render(<SearchBar value="" onChange={jest.fn()} placeholder="Search..." />);
    expect(screen.getByPlaceholderText('Search...')).toBeInTheDocument();
  });

  it('calls onChange when user types', () => {
    const onChange = jest.fn();
    render(<SearchBar value="" onChange={onChange} />);
    const input = screen.getByRole('textbox');
    fireEvent.change(input, { target: { value: 'Elon Musk' } });
    expect(onChange).toHaveBeenCalledWith('Elon Musk');
  });

  it('disables input when disabled=true', () => {
    render(<SearchBar value="" onChange={jest.fn()} disabled />);
    expect(screen.getByRole('textbox')).toBeDisabled();
  });

  it('submit button is hidden when value is empty', () => {
    render(<SearchBar value="" onChange={jest.fn()} />);
    const btn = screen.getByRole('button');
    expect(btn).toBeDisabled();
  });
});

// ─── RiskGauge ────────────────────────────────────────────────────────────────

describe('RiskGauge', () => {
  it('renders HIGH label for score >= 70', () => {
    render(<RiskGauge score={85} />);
    expect(screen.getByText('HIGH RISK')).toBeInTheDocument();
  });

  it('renders MEDIUM label for score 40-69', () => {
    render(<RiskGauge score={55} />);
    expect(screen.getByText('MEDIUM RISK')).toBeInTheDocument();
  });

  it('renders LOW label for score 20-39', () => {
    render(<RiskGauge score={25} />);
    expect(screen.getByText('LOW RISK')).toBeInTheDocument();
  });

  it('renders MINIMAL label for score < 20', () => {
    render(<RiskGauge score={10} />);
    expect(screen.getByText('MINIMAL RISK')).toBeInTheDocument();
  });

  it('renders the numeric score', () => {
    render(<RiskGauge score={72} />);
    expect(screen.getByText('72')).toBeInTheDocument();
  });
});

// ─── ReportCard ───────────────────────────────────────────────────────────────

describe('ReportCard', () => {
  const completedReport: Report = {
    id: '1',
    query: 'Elon Musk financial activities',
    status: 'completed',
    riskScore: 72,
    entityCount: 42,
    createdAt: new Date().toISOString(),
    summary: 'High-risk exposure detected.',
  };

  it('renders query text', () => {
    render(<ReportCard report={completedReport} />);
    expect(screen.getByText('Elon Musk financial activities')).toBeInTheDocument();
  });

  it('renders risk score for completed reports', () => {
    render(<ReportCard report={completedReport} />);
    expect(screen.getByText('72')).toBeInTheDocument();
  });

  it('renders "View full report" link when showLink=true', () => {
    render(<ReportCard report={completedReport} showLink />);
    expect(screen.getByText(/View full report/i)).toBeInTheDocument();
  });

  it('shows running indicator for running reports', () => {
    const runningReport: Report = { ...completedReport, status: 'running', riskScore: 0 };
    render(<ReportCard report={runningReport} />);
    expect(screen.getByText('Running')).toBeInTheDocument();
  });

  it('shows failed indicator for failed reports', () => {
    const failedReport: Report = { ...completedReport, status: 'failed', riskScore: 0 };
    render(<ReportCard report={failedReport} />);
    expect(screen.getByText('Failed')).toBeInTheDocument();
  });
});

// ─── AgentStatusCard ──────────────────────────────────────────────────────────

describe('AgentStatusCard', () => {
  const idleAgent: AgentStatus = {
    id: 'web_search',
    name: 'Web Search Agent',
    status: 'idle',
    queueDepth: 0,
    successCount: 412,
    failureCount: 8,
    currentTask: null,
    lastActive: new Date().toISOString(),
  };

  it('renders agent name', () => {
    render(<AgentStatusCard agent={idleAgent} />);
    expect(screen.getByText('Web Search Agent')).toBeInTheDocument();
  });

  it('renders Idle badge for idle status', () => {
    render(<AgentStatusCard agent={idleAgent} />);
    expect(screen.getByText('Idle')).toBeInTheDocument();
  });

  it('renders Running badge for running status', () => {
    const runningAgent: AgentStatus = {
      ...idleAgent,
      status: 'running',
      currentTask: 'Fetching SEC filings',
    };
    render(<AgentStatusCard agent={runningAgent} />);
    expect(screen.getByText('Running')).toBeInTheDocument();
    expect(screen.getByText('Fetching SEC filings')).toBeInTheDocument();
  });

  it('renders Error badge for error status', () => {
    const errorAgent: AgentStatus = { ...idleAgent, status: 'error' };
    render(<AgentStatusCard agent={errorAgent} />);
    expect(screen.getByText('Error')).toBeInTheDocument();
  });

  it('displays success and failure counts', () => {
    render(<AgentStatusCard agent={idleAgent} />);
    expect(screen.getByText('412')).toBeInTheDocument();
    expect(screen.getByText('8')).toBeInTheDocument();
  });

  it('computes and displays success rate', () => {
    render(<AgentStatusCard agent={idleAgent} />);
    const rate = Math.round((412 / 420) * 100);
    expect(screen.getByText(`${rate}%`)).toBeInTheDocument();
  });
});
