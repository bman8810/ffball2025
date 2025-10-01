import type { Metadata } from 'next';
import './globals.css';
import { QueryProvider } from '../components/QueryProvider';

export const metadata: Metadata = {
  title: 'Fantasy Football Recommendations',
  description: 'AI-powered waiver wire and trade recommendations',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        <QueryProvider>{children}</QueryProvider>
      </body>
    </html>
  );
}
