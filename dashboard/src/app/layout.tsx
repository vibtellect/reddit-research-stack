import type { Metadata } from 'next'
import Link from 'next/link'
import './globals.css'

export const metadata: Metadata = {
  title: 'Reddit Research Dashboard',
  description: 'Market research automation stack for subreddit analysis',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="de">
      <body className="bg-gray-50 text-gray-900 antialiased">
        <div className="flex min-h-screen">
          <nav className="w-56 bg-gray-900 text-white flex flex-col p-4 gap-1 fixed h-full z-10">
            <div className="text-base font-bold mb-6 text-white px-3 pt-2">
              Reddit Research
            </div>
            <NavLink href="/">Market Overview</NavLink>
            <div className="mt-auto pt-4 border-t border-gray-700">
              <a
                href="http://localhost:8080/console"
                target="_blank"
                rel="noopener noreferrer"
                className="block px-3 py-2 text-xs text-gray-400 hover:text-gray-200 transition-colors"
              >
                Hasura Console ↗
              </a>
            </div>
          </nav>
          <main className="ml-56 flex-1 p-8 min-h-screen">{children}</main>
        </div>
      </body>
    </html>
  )
}

function NavLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      className="px-3 py-2 rounded text-gray-300 hover:text-white hover:bg-gray-700 transition-colors text-sm"
    >
      {children}
    </Link>
  )
}
