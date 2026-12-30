import type { ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { clearToken } from "@/lib/api";

const NAV_ITEMS = [
  { to: "/", label: "خانه" },
  { to: "/profile", label: "پروفایل شواهد" },
  { to: "/job", label: "آگهی شغلی" },
  { to: "/settings", label: "تنظیمات مدل" },
];

export default function Layout({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const { pathname } = useLocation();

  function logout() {
    clearToken();
    navigate("/login");
  }

  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      <header className="sticky top-0 z-20 border-b border-stone-200/80 bg-white/90 backdrop-blur">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 py-3.5 flex flex-wrap items-center justify-between gap-3">
          <Link to="/" className="flex items-center gap-2 text-lg font-bold tracking-tight">
            <span className="inline-flex items-center justify-center w-7 h-7 rounded-lg bg-stone-900 text-white text-xs font-bold">
              ر
            </span>
            <span>رزومه‌یار</span>
          </Link>
          <nav className="flex flex-wrap items-center gap-1.5 text-sm">
            {NAV_ITEMS.map((item) => {
              const active = pathname === item.to;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`px-3 py-1.5 rounded-lg transition ${
                    active
                      ? "bg-stone-900 text-white font-medium"
                      : "text-stone-600 hover:text-stone-900 hover:bg-stone-100"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
            <button
              onClick={logout}
              className="px-3 py-1.5 rounded-lg text-stone-500 hover:text-red-700 hover:bg-red-50 transition"
            >
              خروج
            </button>
          </nav>
        </div>
      </header>
      <main className="max-w-4xl mx-auto px-4 sm:px-6 py-8">{children}</main>
    </div>
  );
}
