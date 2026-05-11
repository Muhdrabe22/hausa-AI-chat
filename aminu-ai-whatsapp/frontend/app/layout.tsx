import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'Aminu AI — Hausa Intelligent Assistant',
  description: 'AI chatbot that speaks Hausa, English, and more. Voice + text. Powered by Qwen2.5 on RunPod.',
  icons: { icon: '/favicon.ico' },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ha">
      <body>{children}</body>
    </html>
  );
}
