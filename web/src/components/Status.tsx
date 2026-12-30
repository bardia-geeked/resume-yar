import { Link } from "react-router-dom";

export function Spinner({ className = "w-4 h-4" }: { className?: string }) {
  return (
    <svg
      className={`animate-spin shrink-0 ${className}`}
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
    >
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3.5" />
      <path
        className="opacity-90"
        fill="currentColor"
        d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
      />
    </svg>
  );
}

export function ErrorBox({ message }: { message: string }) {
  if (!message) return null;
  return (
    <p className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-2.5 mb-4 shadow-sm">
      {message}
    </p>
  );
}

export function SuccessBox({ message }: { message: string }) {
  if (!message) return null;
  return (
    <p className="text-sm text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-xl px-4 py-2.5 mb-4 shadow-sm">
      {message}
    </p>
  );
}

export function StatusBox({ message, loading = false }: { message: string; loading?: boolean }) {
  if (!message && !loading) return null;
  return (
    <div className="flex items-center gap-2.5 text-sm text-stone-700 bg-white border border-stone-200 rounded-xl px-4 py-2.5 mb-4 shadow-sm">
      {loading && <Spinner className="w-4 h-4 text-stone-700" />}
      <span>{message || "در حال پردازش…"}</span>
    </div>
  );
}

export function LlmNotice({ configured }: { configured: boolean | undefined }) {
  if (configured !== false) return null;
  return (
    <div className="text-sm text-amber-900 bg-amber-50 border border-amber-200 rounded-xl px-4 py-3 mb-4 flex items-center justify-between gap-3 shadow-sm">
      <span>برای اجرای عامل‌های هوشمند، ابتدا کلید API و تنظیمات مدل را وارد کنید.</span>
      <Link
        to="/settings"
        className="shrink-0 rounded-lg bg-amber-900 hover:bg-amber-950 text-white px-3 py-1.5 text-xs font-medium transition"
      >
        تنظیمات مدل
      </Link>
    </div>
  );
}

export function Empty({ children }: { children: string }) {
  return <p className="text-sm text-stone-500">{children}</p>;
}

export function PageLoading() {
  return (
    <div className="min-h-screen flex items-center justify-center gap-2.5 text-stone-500">
      <Spinner className="w-5 h-5" />
      <span>در حال بارگذاری...</span>
    </div>
  );
}
