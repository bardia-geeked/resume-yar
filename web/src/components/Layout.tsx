import type { ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { clearToken } from "@/lib/api";

export default function Layout({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  function logout() {
    clearToken();
    navigate("/login");
  }
  return (
    <div className="min-h-screen">
      <header className="border-b border-stone-200 bg-white">
        <div className="max-w-3xl mx-auto px-6 py-4 flex items-center justify-between">
          <Link to="/" className="text-xl font-bold">
            رزومه‌یار
          </Link>
          <nav className="flex items-center gap-4 text-sm">
            <Link to="/" className="text-stone-600 hover:text-stone-900">
              خانه
            </Link>
            <Link to="/profile" className="text-stone-600 hover:text-stone-900">
              پروفایل شواهد
            </Link>
            <Link to="/job" className="text-stone-600 hover:text-stone-900">
              آگهی شغلی
            </Link>
            <Link to="/settings" className="text-stone-600 hover:text-stone-900">
              تنظیمات مدل
            </Link>
            <button onClick={logout} className="text-stone-500 hover:text-stone-900">
              خروج
            </button>
          </nav>
        </div>
      </header>
      <main className="max-w-3xl mx-auto px-6 py-8">{children}</main>
    </div>
  );
}
