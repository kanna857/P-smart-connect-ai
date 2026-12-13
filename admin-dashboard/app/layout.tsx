import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'SmartConnect AI — Admin Dashboard',
  description: 'Operations, analytics, and system health portal for SmartConnect AI.',
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
