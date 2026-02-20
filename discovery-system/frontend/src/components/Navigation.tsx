'use client';

import { useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  LayoutDashboard,
  Search,
  FileText,
  Share2,
  Activity,
  Shield,
  ChevronLeft,
  ChevronRight,
  Infinity,
} from 'lucide-react';
import clsx from 'clsx';

const NAV_ITEMS = [
  { href: '/', label: 'Dashboard', icon: LayoutDashboard },
  { href: '/discovery', label: 'Discovery', icon: Search },
  { href: '/reports', label: 'Reports', icon: FileText },
  { href: '/graph', label: 'Knowledge Graph', icon: Share2 },
  { href: '/agents', label: 'Agents', icon: Activity },
  { href: '/governance', label: 'Governance', icon: Shield },
];

export default function Navigation() {
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);

  return (
    <nav
      className={clsx(
        'flex flex-col bg-discovery-navy border-r border-discovery-border transition-all duration-300 flex-shrink-0',
        collapsed ? 'w-16' : 'w-56',
      )}
    >
      {/* Logo */}
      <div className="flex items-center gap-3 px-4 py-5 border-b border-discovery-border">
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-discovery-blue-light to-discovery-purple-light flex items-center justify-center flex-shrink-0">
          <Infinity size={16} className="text-white" />
        </div>
        {!collapsed && (
          <div className="min-w-0">
            <p className="text-sm font-bold text-white truncate">Infinity</p>
            <p className="text-xs text-gray-500 truncate">Discovery</p>
          </div>
        )}
      </div>

      {/* Nav links */}
      <div className="flex-1 py-4 space-y-1 px-2">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              className={clsx(
                'flex items-center gap-3 px-3 py-2.5 rounded-lg transition-all duration-150 group',
                active
                  ? 'bg-discovery-blue/60 text-white border border-discovery-blue-light/30'
                  : 'text-gray-400 hover:text-gray-200 hover:bg-discovery-muted',
              )}
              title={collapsed ? label : undefined}
            >
              <Icon
                size={18}
                className={clsx(
                  'flex-shrink-0',
                  active ? 'text-discovery-blue-bright' : 'group-hover:text-gray-300',
                )}
              />
              {!collapsed && (
                <span className="text-sm font-medium truncate">{label}</span>
              )}
              {active && !collapsed && (
                <span className="ml-auto w-1.5 h-1.5 rounded-full bg-discovery-blue-bright flex-shrink-0" />
              )}
            </Link>
          );
        })}
      </div>

      {/* Collapse toggle */}
      <div className="px-2 pb-4">
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-gray-500
                     hover:text-gray-300 hover:bg-discovery-muted transition-all text-xs"
          title={collapsed ? 'Expand' : 'Collapse'}
        >
          {collapsed ? <ChevronRight size={16} /> : <><ChevronLeft size={16} /><span>Collapse</span></>}
        </button>
      </div>

      {/* System status */}
      {!collapsed && (
        <div className="px-4 py-3 border-t border-discovery-border">
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse flex-shrink-0" />
            <span className="text-xs text-gray-500">System online</span>
          </div>
          <p className="text-xs text-gray-600 mt-0.5 font-mono">v1.0.0 · TAP enabled</p>
        </div>
      )}
    </nav>
  );
}
