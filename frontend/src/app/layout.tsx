import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Alignment Lab",
  description: "AI Safety Research Platform",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-background font-sans antialiased">
        <div className="flex min-h-screen">
          <Sidebar />
          <main className="flex-1 p-6">{children}</main>
        </div>
      </body>
    </html>
  );
}

function Sidebar() {
  const navItems = [
    { href: "/", label: "Dashboard", icon: "LayoutDashboard" },
    { href: "/models", label: "Models", icon: "Bot" },
    { href: "/scenarios", label: "Scenarios", icon: "FileText" },
    { href: "/evals", label: "Evaluations", icon: "FlaskConical" },
    { href: "/results", label: "Results", icon: "BarChart3" },
    { href: "/sandbox", label: "Sandbox", icon: "MessageSquare" },
    { href: "/plugins", label: "Plugins", icon: "Puzzle" },
  ];

  return (
    <aside className="w-64 border-r border-border bg-card p-4">
      <div className="mb-8">
        <h1 className="text-xl font-bold">Alignment Lab</h1>
        <p className="text-sm text-muted-foreground">AI Safety Research</p>
      </div>
      <nav className="space-y-1">
        {navItems.map((item) => (
          <a
            key={item.href}
            href={item.href}
            className="flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium hover:bg-secondary transition-colors"
          >
            {item.label}
          </a>
        ))}
      </nav>
    </aside>
  );
}
