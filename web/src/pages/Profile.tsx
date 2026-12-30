import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import Layout from "@/components/Layout";
import { Empty, ErrorBox, LlmNotice, PageLoading, Spinner, StatusBox } from "@/components/Status";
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
type JobInterviewState = {
  interview_complete: boolean;
  question_count: number;
  interview_evaluation?: InterviewEvaluation | null;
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
  job_interviews?: Record<string, JobInterviewState>;
};
type JobListItem = { id: number; title?: string | null; created_at?: string | null };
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
  const [searchParams, setSearchParams] = useSearchParams();
  const initialJobParam = searchParams.get("job_id");
  const parsedInitialJobId = initialJobParam && !Number.isNaN(Number(initialJobParam)) ? Number(initialJobParam) : null;

  const [profile, setProfile] = useState<ProfileData | null>(null);
  const [jobs, setJobs] = useState<JobListItem[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<number | null>(parsedInitialJobId);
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
  const interviewSectionRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chat]);

  useEffect(() => {
    const param = searchParams.get("job_id");
    if (param && !Number.isNaN(Number(param))) {
      setSelectedJobId(Number(param));
      setTimeout(() => {
        interviewSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 100);
    }
  }, [searchParams]);

  const refresh = useCallback(async (jobId: number | null = selectedJobId) => {
    const interviewUrl = jobId !== null ? `/api/profile/interview?job_id=${jobId}` : "/api/profile/interview";
    const [p, c, r, l, j] = await Promise.all([
      api<ProfileData>("/api/profile"),
      api<ChatMsg[]>(interviewUrl),
      api<Run[]>("/api/profile/runs"),
      getLlmSettings(),
      api<JobListItem[]>("/api/jobs"),
    ]);
    setProfile(p);
    setChat(c);
    setRuns(r);
    setLlmConfigured(l.configured);
    setJobs(j);
  }, [selectedJobId]);

  useEffect(() => {
    if (!getToken()) {
      navigate("/login");
      return;
    }
    refresh(selectedJobId)
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) {
          clearToken();
          navigate("/login");
          return;
        }
        setError(err instanceof ApiError ? err.message : "بارگذاری ناموفق بود");
      })
      .finally(() => setLoading(false));
  }, [navigate, refresh, selectedJobId]);

  function selectInterviewJob(jobId: number | null) {
    setSelectedJobId(jobId);
    if (jobId !== null) {
      setSearchParams({ job_id: String(jobId) });
    } else {
      setSearchParams({});
    }
  }

  async function runSse(path: string, init: RequestInit) {
    setBusy(true);
    setError("");
    setStatus("عامل شروع به کار کرد…");
    await postSse(path, init, {
      onProgress: (d) => setStatus(d.message),
      onDone: async () => {
        setStatus("انجام شد.");
        await refresh(selectedJobId);
      },
      onError: async (detail) => {
        setError(detail);
        await refresh(selectedJobId).catch(() => {});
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
      body: JSON.stringify({ message: message || null, job_id: selectedJobId }),
    });
  }

  async function onFinishInterview() {
    const finishMsg = "مصاحبه را تمام کن و ارزیابی و بازخورد را بده.";
    setChat((prev) => [...prev, { role: "user", content: finishMsg }]);
    await runSse("/api/profile/interview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: finishMsg, job_id: selectedJobId }),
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

  const activeJobState =
    selectedJobId !== null ? profile?.job_interviews?.[String(selectedJobId)] : undefined;
  const activeComplete = selectedJobId !== null ? Boolean(activeJobState?.interview_complete) : Boolean(profile?.interview_complete);
  const activeEvaluation =
    selectedJobId !== null ? activeJobState?.interview_evaluation : profile?.interview_evaluation;
  const selectedJobObj = selectedJobId !== null ? jobs.find((j) => j.id === selectedJobId) : undefined;

  return (
    <Layout>
      <div className="mb-6">
        <h1 className="text-2xl font-bold">پروفایل شواهد</h1>
        <p className="text-sm text-stone-500 mt-1">فقط مهارت‌هایی ثبت می‌شوند که مدرک قابل اثبات داشته باشند.</p>
      </div>
      <ErrorBox message={error} />
      <StatusBox message={status} loading={busy} />
      <LlmNotice configured={llmConfigured} />

      <div className="grid gap-4 md:grid-cols-2 mb-6">
        <form onSubmit={onPdf} className="bg-white border border-stone-200/80 rounded-2xl p-5 shadow-sm space-y-3">
          <h2 className="font-semibold">آپلود رزومه PDF</h2>
          <input name="resume" type="file" accept="application/pdf" className="block w-full text-sm text-stone-600" />
          <button
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-lg bg-stone-900 hover:bg-stone-800 text-white px-4 py-2 text-sm font-medium disabled:opacity-50 transition"
          >
            {busy && <Spinner className="w-3.5 h-3.5" />}
            <span>استخراج شواهد</span>
          </button>
        </form>
        <form onSubmit={onGithub} className="bg-white border border-stone-200/80 rounded-2xl p-5 shadow-sm space-y-3">
          <h2 className="font-semibold">گیت‌هاب</h2>
          <input
            dir="ltr"
            className="w-full rounded-lg border border-stone-300 px-3 py-2 text-left text-sm"
            placeholder="username"
            value={github}
            onChange={(e) => setGithub(e.target.value)}
          />
          <button
            disabled={busy || !github.trim()}
            className="inline-flex items-center gap-2 rounded-lg bg-stone-900 hover:bg-stone-800 text-white px-4 py-2 text-sm font-medium disabled:opacity-50 transition"
          >
            {busy && <Spinner className="w-3.5 h-3.5" />}
            <span>افزودن شواهد</span>
          </button>
        </form>
      </div>

      <section
        ref={interviewSectionRef}
        className="bg-white border border-stone-200/80 rounded-2xl p-5 shadow-sm mb-6 space-y-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-semibold">مصاحبه عامل</h2>
            <p className="text-xs text-stone-500 mt-0.5">
              {selectedJobId !== null
                ? `مصاحبه اختصاصی برای: ${selectedJobObj?.title || `آگهی ${selectedJobId}`}`
                : "مصاحبه عمومی برای تکمیل شواهد پروفایل"}
            </p>
          </div>
          {activeEvaluation && (
            <span className="text-xs font-bold rounded-full bg-stone-900 text-white px-3 py-1">
              نمره: {activeEvaluation.score} از ۱۰
            </span>
          )}
        </div>

        <div className="flex flex-wrap gap-2 pb-2 border-b border-stone-100">
          <button
            type="button"
            onClick={() => selectInterviewJob(null)}
            className={`text-xs rounded-full px-3 py-1.5 border transition ${
              selectedJobId === null
                ? "bg-stone-900 text-white border-stone-900 font-medium"
                : "bg-stone-50 text-stone-700 border-stone-200 hover:bg-stone-100"
            }`}
          >
            مصاحبه عمومی
            {profile?.interview_complete ? " ✓" : ""}
          </button>
          {jobs.map((j) => {
            const jState = profile?.job_interviews?.[String(j.id)];
            const active = selectedJobId === j.id;
            return (
              <button
                key={j.id}
                type="button"
                onClick={() => selectInterviewJob(j.id)}
                className={`text-xs rounded-full px-3 py-1.5 border transition ${
                  active
                    ? "bg-stone-900 text-white border-stone-900 font-medium"
                    : "bg-stone-50 text-stone-700 border-stone-200 hover:bg-stone-100"
                }`}
              >
                {j.title || `آگهی ${j.id}`}
                {jState?.interview_evaluation ? ` (${jState.interview_evaluation.score}/۱۰)` : jState?.interview_complete ? " ✓" : ""}
              </button>
            );
          })}
        </div>

        <div className="space-y-2 max-h-72 overflow-y-auto rounded-xl bg-stone-50/70 p-3 border border-stone-100">
          {chat.length === 0 && <Empty>هنوز سؤالی پرسیده نشده. شروع کنید.</Empty>}
          {chat.map((m, i) => (
            <div
              key={i}
              className={`text-sm rounded-xl px-3.5 py-2.5 ${
                m.role === "user" ? "bg-stone-900 text-white mr-8" : "bg-white border border-stone-200 ml-8 shadow-sm"
              }`}
            >
              {m.content}
            </div>
          ))}
          {busy && (
            <div className="inline-flex items-center gap-2 text-xs text-stone-500 bg-white border border-stone-200 rounded-xl px-3 py-2 ml-8">
              <Spinner className="w-3.5 h-3.5" />
              <span>عامل در حال بررسی پاسخ…</span>
            </div>
          )}
          <div ref={chatEndRef} />
        </div>

        {!activeComplete ? (
          <form onSubmit={onInterview} className="flex flex-wrap gap-2">
            <input
              className="flex-1 min-w-48 rounded-lg border border-stone-300 px-3 py-2 text-sm"
              placeholder={chat.length ? "پاسخ شما…" : "روی «شروع» کلیک کنید تا عامل اولین سؤال را بپرسد"}
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              disabled={busy}
            />
            <button
              disabled={busy}
              className="inline-flex items-center gap-2 rounded-lg bg-stone-900 hover:bg-stone-800 text-white px-4 py-2 text-sm font-medium disabled:opacity-50 transition"
            >
              {busy && <Spinner className="w-3.5 h-3.5" />}
              <span>{chat.length ? "ارسال" : "شروع"}</span>
            </button>
            {chat.length > 0 && (
              <button
                type="button"
                onClick={onFinishInterview}
                disabled={busy}
                className="rounded-lg border border-stone-300 hover:bg-stone-100 px-3 py-2 text-xs font-medium text-stone-700 disabled:opacity-50 transition"
              >
                پایان و ارزیابی
              </button>
            )}
          </form>
        ) : (
          <div className="space-y-3 pt-2 border-t border-stone-100">
            <div className="flex items-center justify-between gap-2">
              <p className="text-sm text-stone-500">مصاحبه تمام شد.</p>
              {activeEvaluation && (
                <span className="text-sm font-bold rounded-full bg-stone-900 text-white px-3 py-1">
                  نمره مصاحبه: {activeEvaluation.score} از ۱۰
                </span>
              )}
            </div>
            {activeEvaluation && (
              <div className="space-y-3 text-sm">
                {activeEvaluation.summary && <p className="text-stone-700">{activeEvaluation.summary}</p>}
                {activeEvaluation.strong_points.length > 0 && (
                  <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3 space-y-1">
                    <p className="font-semibold text-emerald-900">نقاط قوت</p>
                    <ul className="list-disc pr-5 text-emerald-800 space-y-1">
                      {activeEvaluation.strong_points.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {activeEvaluation.weak_points.length > 0 && (
                  <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 space-y-1">
                    <p className="font-semibold text-amber-900">نقاط ضعف</p>
                    <ul className="list-disc pr-5 text-amber-800 space-y-1">
                      {activeEvaluation.weak_points.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {activeEvaluation.suggestions.length > 0 && (
                  <div className="bg-stone-50 border border-stone-200 rounded-xl p-3 space-y-1">
                    <p className="font-semibold text-stone-900">پیشنهادها</p>
                    <ul className="list-disc pr-5 text-stone-700 space-y-1">
                      {activeEvaluation.suggestions.map((item, idx) => (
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

      <section className="bg-white border border-stone-200/80 rounded-2xl p-5 shadow-sm mb-6 space-y-4">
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
            <h3 className="text-xs font-medium text-stone-500 mb-2">مهارت‌های قابل اثبات</h3>
            <ul className="flex flex-wrap gap-2">
              {profile.skills.map((s) => (
                <li key={s.name} className="text-xs bg-stone-100 border border-stone-200 rounded-full px-3 py-1">
                  {s.name}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        <ul className="space-y-3">
          {profile?.evidence.map((e) => (
            <li key={e.id} className="border border-stone-200/70 rounded-xl p-3.5 bg-stone-50/40">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-medium text-sm">{e.title}</p>
                <span className="text-xs text-stone-500 bg-white border border-stone-200 rounded-full px-2.5 py-0.5">
                  {KIND_FA[e.kind] || e.kind} · {SOURCE_FA[e.source] || e.source}
                </span>
              </div>
              {e.description && <p className="text-sm text-stone-700 mt-1.5">{e.description}</p>}
              {e.url && (
                <a className="text-xs underline text-stone-600 hover:text-stone-900 mt-1 inline-block" href={e.url} target="_blank" rel="noreferrer" dir="ltr">
                  {e.url}
                </a>
              )}
            </li>
          ))}
        </ul>
      </section>

      <section className="bg-white border border-stone-200/80 rounded-2xl p-5 shadow-sm space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-semibold">کارهای عامل</h2>
          {runs.length > 0 && (
            <button
              type="button"
              onClick={onClearRuns}
              disabled={busy}
              className="text-xs text-red-600 hover:text-red-800 border border-red-200 rounded-lg px-2.5 py-1 hover:bg-red-50 disabled:opacity-50 transition"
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
