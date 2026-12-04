"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { t } from "@aion/i18n";
import { NAV } from "@/lib/nav";

export function NavLinks() {
  const pathname = usePathname();
  return (
    <nav aria-label="Navigation principale" style={{ display: "contents" }}>
      {NAV.map((item) => {
        const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
        return (
          <Link key={item.href} href={item.href} className="nav-link" aria-current={active ? "page" : undefined}>
            {t(item.label)}
          </Link>
        );
      })}
    </nav>
  );
}
