import {
  Search,
  FileText,
  Globe,
  Bell,
  TrendingUp,
  Users,
  Database,
  Activity,
} from 'lucide-react';
import clsx from 'clsx';

type Color = 'blue' | 'purple' | 'teal' | 'gold' | 'red' | 'green';

interface StatsCardProps {
  label: string;
  value: string | number;
  delta?: string;
  icon: string;
  color: Color;
}

const ICON_MAP: Record<string, React.ElementType> = {
  search: Search,
  file: FileText,
  globe: Globe,
  bell: Bell,
  trend: TrendingUp,
  users: Users,
  database: Database,
  activity: Activity,
};

const COLOR_STYLES: Record<Color, { border: string; glow: string; icon: string; delta: string }> = {
  blue: {
    border: 'border-discovery-blue/40',
    glow: 'shadow-glow-blue',
    icon: 'text-discovery-blue-bright bg-blue-950/50',
    delta: 'text-blue-400',
  },
  purple: {
    border: 'border-discovery-purple/40',
    glow: 'shadow-glow-purple',
    icon: 'text-discovery-purple-bright bg-purple-950/50',
    delta: 'text-purple-400',
  },
  teal: {
    border: 'border-teal-800/40',
    glow: '',
    icon: 'text-teal-400 bg-teal-950/50',
    delta: 'text-teal-400',
  },
  gold: {
    border: 'border-discovery-gold/40',
    glow: 'shadow-glow-gold',
    icon: 'text-discovery-gold-bright bg-amber-950/50',
    delta: 'text-amber-400',
  },
  red: {
    border: 'border-red-900/40',
    glow: '',
    icon: 'text-red-400 bg-red-950/50',
    delta: 'text-red-400',
  },
  green: {
    border: 'border-emerald-900/40',
    glow: '',
    icon: 'text-emerald-400 bg-emerald-950/50',
    delta: 'text-emerald-400',
  },
};

export default function StatsCard({ label, value, delta, icon, color }: StatsCardProps) {
  const Icon = ICON_MAP[icon] ?? Activity;
  const styles = COLOR_STYLES[color];
  const isPositive = delta?.startsWith('+');

  return (
    <div
      className={clsx(
        'card flex items-start gap-4 transition-all hover:scale-[1.02] cursor-default border',
        styles.border,
      )}
    >
      <div className={clsx('p-2.5 rounded-lg flex-shrink-0', styles.icon)}>
        <Icon size={18} />
      </div>
      <div className="min-w-0">
        <p className="text-xs text-gray-500 font-medium uppercase tracking-wider mb-0.5">
          {label}
        </p>
        <p className="text-2xl font-bold text-white font-mono">{value}</p>
        {delta && (
          <p
            className={clsx(
              'text-xs font-medium mt-0.5',
              isPositive ? 'text-emerald-400' : 'text-red-400',
            )}
          >
            {delta} vs last week
          </p>
        )}
      </div>
    </div>
  );
}
