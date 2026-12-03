import { FormEvent, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "@/components/Layout";
import { Empty, ErrorBox, LlmNotice, PageLoading, StatusBox } from "@/components/Status";
import { ApiError, api, clearToken, getLlmSettings, getToken } from "@/lib/api";
import { postSse } from "@/lib/sse";
import { formatDateTime } from "@/lib/utils";

type Skill = { name: string; evidence_ids: string[]; note?: string | null };
type Evidence = {
  id: string;
  kind: string;
  title: string;
  description: string;
  url?: string | null;
  skills_demonstrated: string[];
  source: string;
};
type InterviewEvaluation = {
  score: number;
  strong_points: string[];
  weak_points: string[];
  suggestions: string[];
  summary: string;
};
type ProfileData = {
  full_name?: string | null;
  headline?: string | null;
  github_username?: string | null;
  skills: Skill[];
  evidence: Evidence[];
  gaps_mentioned: string[];
  open_questions: string[];
  interview_complete: boolean;
  question_count: number;
  interview_evaluation?: InterviewEvaluation | null;
};
type ChatMsg = { role: string; content: string };
type RunStep = { node: string; message: string; created_at?: string | null };
type Run = { id: number; kind: string; status: string; created_at?: string | null; steps: RunStep[] };

const KIND_FA: Record<string, string> = {
  project: "پروژه",
  job: "شغل",
  education: "تحصیل",
  github_repo: "مخزن گیت‌هاب",
  link: "لینک",
};
const SOURCE_FA: Record<string, string> = {
  pdf: "رزومه",
  interview: "مصاحبه",
  github: "گیت‌هاب",
};

export default function Profile() {
  const navigate = useNavigate();
  const [profile, setProfile] = useState<ProfileData | null>(null);
  const [chat, setChat] = useState<ChatMsg[]>([]);
  const [runs, setRuns] = useState<Run[]>([]);
  const [llmConfigured, setLlmConfigured] = useState<boolean | undefined>(undefined);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [github, setGithub] = useState("");
  const [answer, setAnswer] = useState("");
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chat]);

  async function refresh() {
    const [p, c, r, l] = await Promise.all([
      api<ProfileData>("/api/profile"),
      api<ChatMsg[]>("/api/profile/interview"),
      api<Run[]>("/api/profile/runs"),
      getLlmSettings(),
    ]);
    setProfile(p);
    setChat(c);
    setRuns(r);
    setLlmConfigured(l.configured);
  }

  useEffect(() => {
    if (!getToken()) {
      navigate("/login");
      return;
    }
    refresh()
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

  async function runSse(path: string, init: RequestInit) {
    setBusy(true);
    setError("");
    setStatus("عامل شروع به کار کرد…");
    await postSse(path, init, {
      onProgress: (d) => setStatus(d.message),
      onDone: async () => {
        setStatus("انجام شد.");
        await refresh();
      },
      onError: async (detail) => {
        setError(detail);
        await refresh().catch(() => {});
      },
    });
    setBusy(false);
  }

  async function onPdf(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const input = e.currentTarget.elements.namedItem("resume") as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) {
      setError("یک فایل PDF انتخاب کنید");
      return;
    }
    const body = new FormData();
    body.append("file", file);
    await runSse("/api/profile/pdf", { method: "POST", body });
  }

  async function onGithub(e: FormEvent) {
    e.preventDefault();
    await runSse("/api/profile/github", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: github.trim() }),
    });
  }

  async function onInterview(e: FormEvent) {
    e.preventDefault();
    const message = answer.trim();
    setAnswer("");
    if (message) {
      setChat((prev) => [...prev, { role: "user", content: message }]);
    }
    await runSse("/api/profile/interview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: message || null }),
    });
  }

  async function onClearRuns() {
    setBusy(true);
    setError("");
    try {
      await api<void>("/api/profile/runs", { method: "DELETE" });
      setRuns([]);
      setStatus("تاریخچه کارهای عامل پاک شد.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "پاک کردن تاریخچه ناموفق بود");
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <PageLoading />;

  return (
    <Layout>
      <h1 className="text-2xl font-bold mb-1">پروفایل شواهد</h1>
      <p className="text-sm text-stone-500 mb-6">فقط مهارت‌هایی ثبت می‌شوند که مدرک داشته باشند.</p>
      <ErrorBox message={error} />
      <StatusBox message={status} />
      <LlmNotice configured={llmConfigured} />

      <div className="grid gap-4 md:grid-cols-2 mb-6">
        <form onSubmit={onPdf} className="bg-white border border-stone-200 rounded-2xl p-5 space-y-3">
          <h2 className="font-semibold">آپلود رزومه PDF</h2>
          <input name="resume" type="file" accept="application/pdf" className="block w-full text-sm" />
          <button disabled={busy} className="rounded-lg bg-stone-900 text-white px-4 py-2 text-sm disabled:opacity-50">
            استخراج شواهد
          </button>
        </form>
        <form onSubmit={onGithub} className="bg-white border border-stone-200 rounded-2xl p-5 space-y-3">
          <h2 className="font-semibold">گیت‌هاب</h2>
          <input
            dir="ltr"
            className="w-full rounded-lg border border-stone-300 px-3 py-2 text-left"
            placeholder="username"
            value={github}
            onChange={(e) => setGithub(e.target.value)}
          />
          <button disabled={busy || !github.trim()} className="rounded-lg bg-stone-900 text-white px-4 py-2 text-sm disabled:opacity-50">
            افزودن شواهد
          </button>
        </form>
      </div>

      <section className="bg-white border border-stone-200 rounded-2xl p-5 mb-6 space-y-3">
        <h2 className="font-semibold">مصاحبه عامل</h2>
        <div className="space-y-2 max-h-72 overflow-y-auto">
          {chat.length === 0 && <Empty>هنوز سؤالی پرسیده نشده. شروع کنید.</Empty>}
          {chat.map((m, i) => (
            <div
              key={i}
              className={`text-sm rounded-xl px-3 py-2 ${m.role === "user" ? "bg-stone-900 text-white mr-8" : "bg-stone-100 ml-8"}`}
            >
              {m.content}
            </div>
          ))}
          <div ref={chatEndRef} />
        </div>
        {!profile?.interview_complete ? (
          <form onSubmit={onInterview} className="flex gap-2">
            <input
              className="flex-1 rounded-lg border border-stone-300 px-3 py-2"
              placeholder={chat.length ? "پاسخ شما…" : "برای شروع خالی بگذارید یا یک پروژه بنویسید"}
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              disabled={busy}
            />
            <button disabled={busy} className="rounded-lg bg-stone-900 text-white px-4 py-2 text-sm disabled:opacity-50">
              {chat.length ? "ارسال" : "شروع"}
            </button>
          </form>
        ) : (
          <div className="space-y-3 pt-2 border-t border-stone-100">
            <div className="flex items-center justify-between gap-2">
              <p className="text-sm text-stone-500">مصاحبه تمام شد.</p>
              {profile.interview_evaluation && (
                <span className="text-sm font-bold rounded-full bg-stone-900 text-white px-3 py-1">
                  نمره مصاحبه: {profile.interview_evaluation.score} از ۱۰
                </span>
              )}
            </div>
            {profile.interview_evaluation && (
              <div className="space-y-3 text-sm">
                {profile.interview_evaluation.summary && (
                  <p className="text-stone-700">{profile.interview_evaluation.summary}</p>
                )}
                {profile.interview_evaluation.strong_points.length > 0 && (
                  <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3 space-y-1">
                    <p className="font-semibold text-emerald-900">نقاط قوت</p>
                    <ul className="list-disc pr-5 text-emerald-800 space-y-1">
                      {profile.interview_evaluation.strong_points.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {profile.interview_evaluation.weak_points.length > 0 && (
                  <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 space-y-1">
                    <p className="font-semibold text-amber-900">نقاط ضعف</p>
                    <ul className="list-disc pr-5 text-amber-800 space-y-1">
                      {profile.interview_evaluation.weak_points.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {profile.interview_evaluation.suggestions.length > 0 && (
                  <div className="bg-stone-50 border border-stone-200 rounded-xl p-3 space-y-1">
                    <p className="font-semibold text-stone-900">پیشنهادها</p>
                    <ul className="list-disc pr-5 text-stone-700 space-y-1">
                      {profile.interview_evaluation.suggestions.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </section>

      <section className="bg-white border border-stone-200 rounded-2xl p-5 mb-6 space-y-4">
        <h2 className="font-semibold">شواهد ذخیره‌شده</h2>
        {!profile?.evidence.length && <Empty>هنوز شاهدی ثبت نشده.</Empty>}
        {profile?.full_name && <p className="text-sm">نام: {profile.full_name}</p>}
        {profile?.github_username && (
          <p className="text-sm" dir="ltr">
            GitHub: {profile.github_username}
          </p>
        )}
        {profile?.skills.length ? (
          <div>
            <h3 className="text-sm font-medium mb-2">مهارت‌های مستند</h3>
            <ul className="flex flex-wrap gap-2">
              {profile.skills.map((s) => (
                <li key={s.name} className="text-xs bg-stone-100 rounded-full px-3 py-1">
                  {s.name}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        <ul className="space-y-3">
          {profile?.evidence.map((e) => (
            <li key={e.id} className="border border-stone-100 rounded-xl p-3">
              <p className="font-medium">{e.title}</p>
              <p className="text-xs text-stone-500">
                {KIND_FA[e.kind] || e.kind} · {SOURCE_FA[e.source] || e.source}
              </p>
              {e.description && <p className="text-sm mt-1">{e.description}</p>}
              {e.url && (
                <a className="text-xs underline" href={e.url} target="_blank" rel="noreferrer" dir="ltr">
                  {e.url}
                </a>
              )}
            </li>
          ))}
        </ul>
      </section>

      <section className="bg-white border border-stone-200 rounded-2xl p-5 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-semibold">کارهای عامل</h2>
          {runs.length > 0 && (
            <button
              type="button"
              onClick={onClearRuns}
              disabled={busy}
              className="text-xs text-red-600 hover:text-red-800 border border-red-200 rounded-lg px-2.5 py-1 hover:bg-red-50 disabled:opacity-50"
            >
              پاک کردن تاریخچه
            </button>
          )}
        </div>
        {runs.length === 0 && <Empty>هنوز اجرایی ثبت نشده.</Empty>}
        {runs.map((run) => (
          <div key={run.id} className="text-sm border-t border-stone-100 pt-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-medium">
                {run.kind} — {run.status}
              </p>
              {run.created_at && (
                <time dateTime={run.created_at} className="text-xs text-stone-400">
                  {formatDateTime(run.created_at)}
                </time>
              )}
            </div>
            <ul className="mt-1 space-y-1 text-stone-600">
              {run.steps.map((s, i) => (
                <li key={i} className="flex flex-wrap items-center justify-between gap-2">
                  <span>{s.message}</span>
                  {s.created_at && (
                    <time dateTime={s.created_at} className="text-xs text-stone-400">
                      {formatDateTime(s.created_at)}
                    </time>
                  )}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </section>
    </Layout>
  );
}
