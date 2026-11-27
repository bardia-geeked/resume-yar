import { FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "@/components/Layout";
import { ErrorBox, PageLoading, SuccessBox } from "@/components/Status";
import {
  ApiError,
  clearToken,
  getLlmSettings,
  LlmSettings,
  resetLlmSettings,
  testLlmSettings,
  updateLlmSettings,
} from "@/lib/api";

const PRESETS = [
  {
    label: "OpenAI",
    base_url: "https://api.openai.com/v1",
    model: "gpt-4o-mini",
    model_strong: "gpt-4o",
  },
  {
    label: "OpenRouter",
    base_url: "https://openrouter.ai/api/v1",
    model: "openai/gpt-4o-mini",
    model_strong: "openai/gpt-4o",
  },
  {
    label: "Groq",
    base_url: "https://api.groq.com/openai/v1",
    model: "llama-3.1-8b-instant",
    model_strong: "llama-3.3-70b-versatile",
  },
  {
    label: "Ollama محلی",
    base_url: "http://localhost:11434/v1",
    model: "qwen2.5:7b",
    model_strong: "",
  },
];

const SOURCE_LABEL: Record<LlmSettings["source"], string> = {
  user: "تنظیمات شخصی شما",
  server: "پیش‌فرض سرور",
  unconfigured: "تنظیم نشده",
};

export default function Settings() {
  const navigate = useNavigate();
  const [info, setInfo] = useState<LlmSettings | null>(null);
  const [apiKey, setApiKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [baseUrl, setBaseUrl] = useState("");
  const [model, setModel] = useState("");
  const [modelStrong, setModelStrong] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  function applyResponse(data: LlmSettings) {
    setInfo(data);
    setBaseUrl(data.base_url || "");
    setModel(data.model || "");
    setModelStrong(data.model_strong || "");
    setApiKey("");
  }

  useEffect(() => {
    getLlmSettings()
      .then(applyResponse)
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) {
          clearToken();
          navigate("/login");
          return;
        }
        setError(err instanceof ApiError ? err.message : "بارگذاری تنظیمات ناموفق بود");
      })
      .finally(() => setLoading(false));
  }, [navigate]);

  async function onSave(e: FormEvent) {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      const data = await updateLlmSettings({
        api_key: apiKey.trim() || undefined,
        base_url: baseUrl.trim(),
        model: model.trim(),
        model_strong: modelStrong.trim(),
      });
      applyResponse(data);
      setSuccess("تنظیمات مدل با موفقیت ذخیره شد.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "ذخیره تنظیمات ناموفق بود");
    } finally {
      setSaving(false);
    }
  }

  async function onTest() {
    setError("");
    setSuccess("");
    setTesting(true);
    try {
      const res = await testLlmSettings({
        api_key: apiKey.trim() || undefined,
        base_url: baseUrl.trim() || undefined,
        model: model.trim() || undefined,
      });
      setSuccess(`${res.message} (${res.model})`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "تست اتصال ناموفق بود");
    } finally {
      setTesting(false);
    }
  }

  async function onReset() {
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      const data = await resetLlmSettings();
      applyResponse(data);
      setSuccess("تنظیمات شخصی پاک شد.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "حذف تنظیمات ناموفق بود");
    } finally {
      setSaving(false);
    }
  }

  async function onClearKey() {
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      const data = await updateLlmSettings({ clear_api_key: true });
      applyResponse(data);
      setSuccess("کلید API شخصی حذف شد.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "حذف کلید ناموفق بود");
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <PageLoading />;

  return (
    <Layout>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">تنظیمات مدل هوش مصنوعی</h1>
          <p className="text-sm text-stone-500 mt-1">
            کلید API، آدرس سرویس‌دهنده سازگار با OpenAI و نام مدل‌ها را تنظیم کنید.
          </p>
        </div>
        {info && (
          <span
            className={`text-xs rounded-full px-3 py-1 border ${
              info.configured
                ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                : "bg-amber-50 text-amber-800 border-amber-200"
            }`}
          >
            وضعیت: {SOURCE_LABEL[info.source]}
          </span>
        )}
      </div>

      <ErrorBox message={error} />
      <SuccessBox message={success} />

      <section className="bg-white border border-stone-200 rounded-2xl p-5 mb-4">
        <p className="text-xs font-medium text-stone-500 mb-2">پیکربندی سریع ارائه‌دهنده</p>
        <div className="flex flex-wrap gap-2">
          {PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              onClick={() => {
                setBaseUrl(p.base_url);
                setModel(p.model);
                setModelStrong(p.model_strong);
              }}
              className="rounded-lg border border-stone-300 px-3 py-1.5 text-xs hover:bg-stone-50"
            >
              {p.label}
            </button>
          ))}
        </div>
      </section>

      <form onSubmit={onSave} className="bg-white border border-stone-200 rounded-2xl p-6 space-y-4">
        <div>
          <div className="flex items-center justify-between mb-1">
            <label htmlFor="llm-api-key" className="text-sm font-medium">
              کلید API
            </label>
            <div className="flex items-center gap-3 text-xs">
              <button
                type="button"
                onClick={() => setShowKey((v) => !v)}
                className="text-stone-600 hover:text-stone-900 underline"
              >
                {showKey ? "مخفی کردن" : "نمایش"}
              </button>
              {info?.has_api_key && (
                <button
                  type="button"
                  onClick={onClearKey}
                  disabled={saving}
                  className="text-red-600 hover:text-red-800 underline disabled:opacity-50"
                >
                  حذف کلید ذخیره‌شده
                </button>
              )}
            </div>
          </div>
          <input
            id="llm-api-key"
            type={showKey ? "text" : "password"}
            dir="ltr"
            autoComplete="off"
            placeholder={
              info?.has_api_key && info.api_key_masked
                ? `کلید ذخیره شده: ${info.api_key_masked} (برای تغییر، کلید جدید وارد کنید)`
                : "sk-..."
            }
            className="w-full rounded-lg border border-stone-300 px-3 py-2 text-left text-sm"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
          />
          <p className="text-xs text-stone-500 mt-1">
            کلید فقط برای حساب کاربری شما در پایگاه‌داده ذخیره می‌شود و پس از ذخیره به‌صورت کامل نمایش داده نمی‌شود.
          </p>
        </div>

        <label className="block space-y-1">
          <span className="text-sm font-medium">آدرس پایه (Base URL)</span>
          <input
            type="url"
            required
            dir="ltr"
            placeholder="https://api.openai.com/v1"
            className="w-full rounded-lg border border-stone-300 px-3 py-2 text-left text-sm"
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
          />
        </label>

        <div className="grid gap-4 md:grid-cols-2">
          <label className="block space-y-1">
            <span className="text-sm font-medium">مدل اصلی (سریع / استخراج)</span>
            <input
              type="text"
              required
              dir="ltr"
              placeholder="gpt-4o-mini"
              className="w-full rounded-lg border border-stone-300 px-3 py-2 text-left text-sm"
              value={model}
              onChange={(e) => setModel(e.target.value)}
            />
          </label>
          <label className="block space-y-1">
            <span className="text-sm font-medium">مدل قوی (اختیاری — تطبیق و رزومه)</span>
            <input
              type="text"
              dir="ltr"
              placeholder="اگر خالی باشد از مدل اصلی استفاده می‌شود"
              className="w-full rounded-lg border border-stone-300 px-3 py-2 text-left text-sm"
              value={modelStrong}
              onChange={(e) => setModelStrong(e.target.value)}
            />
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-2">
          <button
            type="submit"
            disabled={saving || testing}
            className="rounded-lg bg-stone-900 text-white px-4 py-2 text-sm font-medium disabled:opacity-50"
          >
            {saving ? "در حال ذخیره..." : "ذخیره تنظیمات"}
          </button>
          <button
            type="button"
            onClick={onTest}
            disabled={saving || testing}
            className="rounded-lg border border-stone-300 px-4 py-2 text-sm font-medium hover:bg-stone-50 disabled:opacity-50"
          >
            {testing ? "در حال تست اتصال..." : "تست اتصال"}
          </button>
          {info?.using_user_settings && (
            <button
              type="button"
              onClick={onReset}
              disabled={saving || testing}
              className="rounded-lg border border-red-200 text-red-700 px-4 py-2 text-sm hover:bg-red-50 disabled:opacity-50"
            >
              بازگشت به پیش‌فرض سرور
            </button>
          )}
        </div>
      </form>
    </Layout>
  );
}
