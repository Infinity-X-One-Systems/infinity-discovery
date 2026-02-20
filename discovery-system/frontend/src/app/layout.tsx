import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'Infinity Discovery — Universal Discovery System',
  description: 'AI-powered universal discovery and intelligence platform',
};

import Navigation from '@/components/Navigation';

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="font-sans bg-discovery-bg text-gray-100 min-h-screen">
        <div className="flex h-screen overflow-hidden">
          <Navigation />
          <main className="flex-1 overflow-y-auto bg-discovery-bg">
            <div className="p-6 min-h-full">{children}</div>
          </main>
        </div>
      </body>
    </html>
  );
}
