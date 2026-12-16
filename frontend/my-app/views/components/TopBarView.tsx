"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { NavigationController } from "@/controllers/NavigationController";

export function TopBarView() {
  const pathname = usePathname();
  const navigationController = NavigationController.getInstance();
  const navItems = navigationController.getNavItems();

  return (
    <header className="sticky top-0 z-20 border-b border-outline bg-surface/80 backdrop-blur-md">
      <div className="mx-auto flex h-16 w-full max-w-4xl items-center justify-between gap-2 px-3 sm:px-6">
        <Link
          href="/"
          className="flex shrink-0 items-center gap-3 rounded-full py-1 pr-3 text-sm font-semibold tracking-tight text-on-surface transition-opacity hover:opacity-85"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-primary text-xs font-bold text-on-primary shadow-sm">
            M3
          </span>
          <span>Moja Aplikacja</span>
        </Link>

        <nav
          aria-label="Nawigacja główna"
          className="flex min-w-0 flex-1 items-center justify-end gap-1 overflow-x-auto whitespace-nowrap"
        >
          {navItems.map((item) => {
            const isActive = navigationController.isActiveRoute(
              pathname,
              item.href
            );
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`shrink-0 rounded-full px-2 py-2 text-xs font-medium transition-all sm:px-4 sm:text-sm ${
                  isActive
                    ? "bg-primary-container text-on-primary-container shadow-xs"
                    : "text-on-surface-variant hover:bg-surface-container-high hover:text-on-surface"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
