import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import Layout from "@/components/Layout";
import { ErrorBox, LlmNotice, PageLoading } from "@/components/Status";
import { ApiError, clearToken, me, User } from "@/lib/api";

export default function Home() {
  const navigate = useNavigate();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    me()
      .then(setUser)
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) {
          clearToken();
          navigate("/login");
          return;
        }
        setError(err instanceof ApiError ? err.message : "بارگذاری ناموفق بود");
      })
      .finally(() => setLoading(false));
  }, [navigate]);

  if (loading) return <PageLoading />;

  const usage = user?.usage;
  const llm = user?.llm;
  const spendPct = usage ? Math.min(100, Math.round((usage.spent_usd_today / Math.max(usage.daily_cap_usd, 0.0001)) * 100)) : 0;
  const runPct = usage ? Math.min(100, Math.round((usage.runs_last_hour / Math.max(usage.rate_limit_per_hour, 1)) * 100)) : 0;

  return (
    <Layout>
      <ErrorBox message={error} />
      <LlmNotice configured={llm?.configured} />

      <section className="bg-white border border-stone-200/80 rounded-2xl p-6 shadow-sm space-y-4 mb-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-bold text-stone-900">داشبورد رزومه‌یار</h1>
            <p className="text-sm text-stone-500 mt-1">
              پروفایل شواهد بسازید، آگهی را تحلیل کنید، با عامل مصاحبه کنید و رزومه قابل اثبات بگیرید.
            </p>
          </div>
          <span className="text-xs bg-stone-100 text-stone-700 rounded-full px-3 py-1 font-medium" dir="ltr">
            {user?.email}
          </span>
        </div>

        <div className="grid gap-3 sm:grid-cols-3 pt-2">
          <Link
            to="/profile"
            className="group rounded-xl border border-stone-200 bg-stone-900 text-white p-4 hover:bg-stone-800 transition"
          >
            <p className="font-semibold text-sm">۱. پروفایل شواهد</p>
            <p className="text-xs text-stone-300 mt-1">آپلود رزومه PDF، گیت‌هاب و مصاحبه با عامل</p>
          </Link>
          <Link
            to="/job"
            className="group rounded-xl border border-stone-200 bg-white p-4 hover:border-stone-400 hover:bg-stone-50 transition"
          >
            <p className="font-semibold text-sm text-stone-900">۲. آگهی شغلی</p>
            <p className="text-xs text-stone-500 mt-1">تحلیل آگهی، تطبیق شواهد و خروجی PDF</p>
          </Link>
          <Link
            to="/settings"
            className="group rounded-xl border border-stone-200 bg-white p-4 hover:border-stone-400 hover:bg-stone-50 transition"
          >
            <p className="font-semibold text-sm text-stone-900">۳. تنظیمات مدل</p>
            <p className="text-xs text-stone-500 mt-1">کلید API و انتخاب مدل هوش مصنوعی</p>
          </Link>
        </div>
      </section>

      <div className="grid gap-4 md:grid-cols-2">
        {llm && (
          <section className="bg-white border border-stone-200/80 rounded-2xl p-5 shadow-sm space-y-2 text-sm text-stone-600">
            <div className="flex items-center justify-between mb-1">
              <h2 className="font-semibold text-stone-900">وضعیت مدل هوش مصنوعی</h2>
              <Link to="/settings" className="text-xs font-medium underline text-stone-900">
                ویرایش
              </Link>
            </div>
            <p className="flex items-center gap-2">
              <span>وضعیت:</span>
              <span
                className={`text-xs rounded-full px-2.5 py-0.5 border ${
                  llm.configured
                    ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                    : "bg-amber-50 text-amber-800 border-amber-200"
                }`}
              >
                {llm.source === "user"
                  ? "پیکربندی شخصی"
                  : llm.source === "server"
                    ? "پیش‌فرض سرور"
                    : "تنظیم نشده"}
              </span>
            </p>
            {llm.model && (
              <p>
                مدل فعال:{" "}
                <span dir="ltr" className="font-mono text-xs bg-stone-100 px-2 py-0.5 rounded">
                  {llm.model}
                </span>
              </p>
            )}
          </section>
        )}

        {usage && (
          <section className="bg-white border border-stone-200/80 rounded-2xl p-5 shadow-sm space-y-3 text-sm text-stone-600">
            <h2 className="font-semibold text-stone-900">سقف مصرف امروز</h2>
            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <span>هزینه روزانه</span>
                <span>
                  {usage.spent_usd_today.toFixed(4)} / {usage.daily_cap_usd.toFixed(2)} دلار
                </span>
              </div>
              <div className="h-1.5 rounded-full bg-stone-100 overflow-hidden">
                <div className="h-full bg-stone-900 rounded-full" style={{ width: `${spendPct}%` }} />
              </div>
            </div>
            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <span>اجراهای این ساعت</span>
                <span>
                  {usage.runs_last_hour} / {usage.rate_limit_per_hour}
                </span>
              </div>
              <div className="h-1.5 rounded-full bg-stone-100 overflow-hidden">
                <div className="h-full bg-stone-700 rounded-full" style={{ width: `${runPct}%` }} />
              </div>
            </div>
          </section>
        )}
      </div>
    </Layout>
  );
}
