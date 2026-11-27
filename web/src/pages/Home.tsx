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

  return (
    <Layout>
      <ErrorBox message={error} />
      <LlmNotice configured={llm?.configured} />
      <section className="bg-white border border-stone-200 rounded-2xl p-6 space-y-3 mb-4">
        <p className="text-stone-600">سلام، خوش آمدید.</p>
        <p className="font-medium" dir="ltr">
          {user?.email}
        </p>
        <p className="text-sm text-stone-500">
          پروفایل شواهد بسازید، آگهی را بچسبانید، بازخورد بدهید، و رزومه قابل اثبات بگیرید.
        </p>
        <div className="flex flex-wrap gap-2">
          <Link to="/profile" className="inline-block rounded-lg bg-stone-900 text-white px-4 py-2 text-sm font-medium">
            پروفایل شواهد
          </Link>
          <Link to="/job" className="inline-block rounded-lg border border-stone-300 px-4 py-2 text-sm font-medium">
            آگهی شغلی
          </Link>
          <Link to="/settings" className="inline-block rounded-lg border border-stone-300 px-4 py-2 text-sm font-medium">
            تنظیمات مدل
          </Link>
        </div>
      </section>
      {llm && (
        <section className="bg-white border border-stone-200 rounded-2xl p-6 space-y-1 text-sm text-stone-600 mb-4">
          <div className="flex items-center justify-between mb-2">
            <h2 className="font-semibold text-stone-900">وضعیت مدل هوش مصنوعی</h2>
            <Link to="/settings" className="text-xs underline text-stone-900">
              ویرایش
            </Link>
          </div>
          <p>
            وضعیت:{" "}
            {llm.source === "user"
              ? "پیکربندی شخصی"
              : llm.source === "server"
                ? "پیش‌فرض سرور"
                : "تنظیم نشده"}
          </p>
          {llm.model && (
            <p>
              مدل فعال:{" "}
              <span dir="ltr" className="font-mono text-xs">
                {llm.model}
              </span>
            </p>
          )}
        </section>
      )}
      {usage && (
        <section className="bg-white border border-stone-200 rounded-2xl p-6 space-y-1 text-sm text-stone-600">
          <h2 className="font-semibold text-stone-900 mb-2">سقف مصرف امروز</h2>
          <p>
            هزینه: {usage.spent_usd_today.toFixed(4)} از {usage.daily_cap_usd.toFixed(2)} دلار
          </p>
          <p>
            اجراهای این ساعت: {usage.runs_last_hour} از {usage.rate_limit_per_hour}
          </p>
        </section>
      )}
    </Layout>
  );
}
