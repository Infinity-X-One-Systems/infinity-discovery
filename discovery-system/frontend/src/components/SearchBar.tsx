'use client';

import { useRouter } from 'next/navigation';
import { Search, ArrowRight } from 'lucide-react';

interface SearchBarProps {
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
  disabled?: boolean;
  navigateOnSubmit?: boolean;
}

export default function SearchBar({
  value,
  onChange,
  placeholder = 'Search...',
  disabled = false,
  navigateOnSubmit = false,
}: SearchBarProps) {
  const router = useRouter();

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!value.trim()) return;
    if (navigateOnSubmit) {
      router.push(`/discovery?q=${encodeURIComponent(value.trim())}`);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="relative flex items-center">
      <Search
        size={18}
        className="absolute left-4 text-gray-500 pointer-events-none"
      />
      <input
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        disabled={disabled}
        className="input pl-11 pr-24 text-base py-3 disabled:opacity-50 disabled:cursor-not-allowed"
        autoComplete="off"
      />
      <button
        type="submit"
        disabled={!value.trim() || disabled}
        className="absolute right-2 btn-primary py-1.5 px-3 text-sm disabled:opacity-0 transition-opacity"
      >
        Go <ArrowRight size={13} />
      </button>
    </form>
  );
}
