import {
  Activity,
  Atom,
  BatteryCharging,
  BookOpen,
  Bot,
  Dna,
  Flame,
  FlaskConical,
  Gem,
  Hexagon,
  LineChart,
  Pill,
  Sparkles,
  Waves,
} from 'lucide-react';

const ICON_MAP: Record<
  string,
  React.ComponentType<{ className?: string; 'aria-hidden'?: boolean | 'true' | 'false' }>
> = {
  Atom,
  Activity,
  Sparkles,
  Hexagon,
  Pill,
  Waves,
  Gem,
  BatteryCharging,
  FlaskConical,
  Flame,
  Bot,
  LineChart,
  Dna,
  BookOpen,
};

export function DomainIcon({ name, className = 'w-4 h-4' }: { name: string; className?: string }) {
  const Icon = ICON_MAP[name] || Atom;
  return <Icon className={className} aria-hidden="true" />;
}
