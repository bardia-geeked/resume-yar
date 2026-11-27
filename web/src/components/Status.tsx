import { Link } from "react-router-dom";

export function ErrorBox({ message }: { message: string }) {
  if (!message) return null;
  return (
    <p className="text-sm text-red-700 bg-red-50 border border-red-100 rounded-lg px-3 py-2 mb-4">{message}</p>
  );
}

export function SuccessBox({ message }: { message: string }) {
  if (!message) return null;
  return (
    <p className="text-sm text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-lg px-3 py-2 mb-4">
      {message}
    </p>
  );
}

export function StatusBox({ message }: { message: string }) {
  if (!message) return null;
  return <p className="text-sm text-stone-700 bg-stone-100 rounded-lg px-3 py-2 mb-4">{message}</p>;
}

export function LlmNotice({ configured }: { configured: boolean | undefined }) {
  if (configured !== false) return null;
  return (
    <div className="text-sm text-amber-900 bg-amber-50 border border-amber-200 rounded-xl px-4 py-3 mb-4 flex items-center justify-between gap-3">
      <span>برای اجرای عامل‌های هوشمند، ابتدا کلید API و تنظیمات مدل را وارد کنید.</span>
      <Link
        to="/settings"
        className="shrink-0 rounded-lg bg-amber-900 text-white px-3 py-1.5 text-xs font-medium"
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
  return <div className="min-h-screen flex items-center justify-center text-stone-500">در حال بارگذاری...</div>;
}
