import { FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "@/components/Layout";
import { Empty, ErrorBox, LlmNotice, StatusBox } from "@/components/Status";
import { ApiError, api, clearToken, downloadResumePdf, getLlmSettings, getToken } from "@/lib/api";
import { postSse } from "@/lib/sse";

type Analysis = {
  title?: string | null;
  seniority: string;
  must_haves: string[];
  nice_to_haves: string[];
  red_flags: string[];
  summary: string;
};
type Provable = { requirement: string; reason: string; evidence_ids: string[] };
type Reword = { requirement: string; current_wording: string; suggested_wording: string; reason: string; evidence_ids: string[] };
type Gap = { requirement: string; priority: string; reason: string };
type Fit = { verdict: string; score?: number | null; reasons: string[] };
type Match = { provable: Provable[]; reword: Reword[]; gaps: Gap[]; fit: Fit };
type PlanItem = { requirement: string; priority: string; what_to_learn: string; mini_project: string };
type ResumeBullet = { text: string; evidence_ids: string[] };
type ResumeSection = { title: string; bullets: ResumeBullet[] };
type ResumeData = {
  language: string;
  full_name: string;
  headline: string;
  summary: string;
  skills: string[];
  sections: ResumeSection[];
};
type JobDetail = {
  id: number;
  text: string;
  analysis: Analysis | null;
  match: Match | null;
  plan: { items: PlanItem[] } | null;
  resume: ResumeData | null;
  evidence_lookup: Record<string, { title: string; kind: string; source: string }>;
};
type JobListItem = { id: number; title?: string | null; created_at?: string | null };

const SENIORITY: Record<string, string> = {
  intern: "کارآموز",
  junior: "جونیور",
  mid: "میان‌سطح",
  senior: "سینیور",
  unknown: "نامشخص",
};
const VERDICT: Record<string, string> = {
  fit: "مناسب",
  partial: "نسبتاً مناسب",
  not_fit: "نامناسب",
};
const PRIORITY: Record<string, string> = {
  must_have: "ضروری",
  nice_to_have: "ترجیحی",
};

export default function Job() {
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [llmConfigured, setLlmConfigured] = useState<boolean | undefined>(undefined);
  const [job, setJob] = useState<JobDetail | null>(null);
  const [jobs, setJobs] = useState<JobListItem[]>([]);
  const [feedback, setFeedback] = useState("");
  const [chat, setChat] = useState<{ role: string; content: string }[]>([]);

  async function loadList() {
    const [list, llm] = await Promise.all([api<JobListItem[]>("/api/jobs"), getLlmSettings()]);
    setJobs(list);
    setLlmConfigured(llm.configured);
    if (list[0] && !job) {
      const detail = await api<JobDetail>(`/api/jobs/${list[0].id}`);
      setJob(detail);
      const history = await api<{ role: string; content: string }[]>(`/api/jobs/${list[0].id}/feedback`);
      setChat(history);
    }
  }

  useEffect(() => {
    if (!getToken()) {
      navigate("/login");
      return;
    }
    loadList().catch((err) => {
      if (err instanceof ApiError && err.status === 401) {
        clearToken();
        navigate("/login");
      }
    });
  }, [navigate]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setStatus("عامل شروع به کار کرد…");
    await postSse(
      "/api/jobs",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      },
      {
        onProgress: (d) => setStatus(d.message),
        onDone: async (data) => {
          setStatus("انجام شد.");
          setJob(data as unknown as JobDetail);
          const list = await api<JobListItem[]>("/api/jobs");
          setJobs(list);
        },
        onError: (detail) => setError(detail),
      },
    );
    setBusy(false);
  }

  async function openJob(id: number) {
    setError("");
    try {
      setJob(await api<JobDetail>(`/api/jobs/${id}`));
      setChat(await api<{ role: string; content: string }[]>(`/api/jobs/${id}/feedback`));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "بارگذاری ناموفق بود");
    }
  }

  async function onFeedback(e: FormEvent) {
    e.preventDefault();
    if (!job) return;
    const message = feedback.trim();
    if (!message) return;
    setFeedback("");
    setBusy(true);
    setError("");
    setStatus("عامل شروع به کار کرد…");
    await postSse(
      `/api/jobs/${job.id}/feedback`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      },
      {
        onProgress: (d) => setStatus(d.message),
        onDone: async (data) => {
          setStatus("انجام شد.");
          setJob(data as unknown as JobDetail);
          setChat(await api<{ role: string; content: string }[]>(`/api/jobs/${job.id}/feedback`));
        },
        onError: (detail) => setError(detail),
      },
    );
    setBusy(false);
  }

  async function onResume() {
    if (!job) return;
    setBusy(true);
    setError("");
    setStatus("در حال نوشتن رزومه…");
    await postSse(
      `/api/jobs/${job.id}/resume`,
      { method: "POST" },
      {
        onProgress: (d) => setStatus(d.message),
        onDone: (data) => {
          setStatus("رزومه آماده شد.");
          setJob(data as unknown as JobDetail);
        },
        onError: (detail) => setError(detail),
      },
    );
    setBusy(false);
  }

  async function openPdf() {
    if (!job) return;
    try {
      await downloadResumePdf(job.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "دانلود ناموفق بود");
    }
  }

  const lookup = job?.evidence_lookup || {};

  return (
    <Layout>
      <h1 className="text-2xl font-bold mb-1">آگهی شغلی</h1>
      <p className="text-sm text-stone-500 mb-6">متن یک آگهی را بچسبانید. عامل آن را با شواهد شما مقایسه می‌کند.</p>
      <ErrorBox message={error} />
      <StatusBox message={status} />
      <LlmNotice configured={llmConfigured} />

      <form onSubmit={onSubmit} className="bg-white border border-stone-200 rounded-2xl p-5 space-y-3 mb-6">
        <textarea
          className="w-full min-h-40 rounded-lg border border-stone-300 px-3 py-2 text-sm"
          placeholder="متن آگهی را اینجا بچسبانید…"
          value={text}
          onChange={(e) => setText(e.target.value)}
          required
          minLength={20}
        />
        <button disabled={busy || text.trim().length < 20} className="rounded-lg bg-stone-900 text-white px-4 py-2 text-sm disabled:opacity-50">
          {busy ? "در حال تحلیل…" : "تحلیل و تطبیق"}
        </button>
      </form>

      {jobs.length > 0 && (
        <div className="flex flex-wrap gap-2 mb-6">
          {jobs.map((j) => (
            <button
              key={j.id}
              onClick={() => openJob(j.id)}
              className={`text-xs rounded-full px-3 py-1 border ${job?.id === j.id ? "bg-stone-900 text-white border-stone-900" : "bg-white border-stone-200"}`}
            >
              {j.title || `آگهی ${j.id}`}
            </button>
          ))}
        </div>
      )}

      {!job && <Empty>هنوز آگهی‌ای تحلیل نشده.</Empty>}

      {job?.analysis && (
        <section className="bg-white border border-stone-200 rounded-2xl p-5 mb-4 space-y-2">
          <h2 className="font-semibold">{job.analysis.title || "تحلیل آگهی"}</h2>
          <p className="text-sm">سطح: {SENIORITY[job.analysis.seniority] || job.analysis.seniority}</p>
          <p className="text-sm text-stone-600">{job.analysis.summary}</p>
          {job.analysis.must_haves.length > 0 && (
            <p className="text-sm">ضروری: {job.analysis.must_haves.join("، ")}</p>
          )}
          {job.analysis.nice_to_haves.length > 0 && (
            <p className="text-sm">ترجیحی: {job.analysis.nice_to_haves.join("، ")}</p>
          )}
          {job.analysis.red_flags.length > 0 && (
            <ul className="text-sm text-red-700 list-disc pr-5">
              {job.analysis.red_flags.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          )}
        </section>
      )}

      {job?.match && (
        <>
          <section className="bg-white border border-stone-200 rounded-2xl p-5 mb-4 space-y-2">
            <h2 className="font-semibold">تناسب</h2>
            <p className="text-sm font-medium">
              {VERDICT[job.match.fit.verdict] || job.match.fit.verdict}
              {job.match.fit.score != null ? ` — ${job.match.fit.score}` : ""}
            </p>
            <ul className="text-sm list-disc pr-5 space-y-1">
              {job.match.fit.reasons.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          </section>

          <section className="bg-white border border-stone-200 rounded-2xl p-5 mb-4 space-y-3">
            <h2 className="font-semibold">قابل اثبات الان</h2>
            {job.match.provable.length === 0 && <p className="text-sm text-stone-500">موردی نیست.</p>}
            {job.match.provable.map((p, i) => (
              <div key={i} className="border border-stone-100 rounded-xl p-3">
                <p className="font-medium text-sm">{p.requirement}</p>
                <p className="text-sm text-stone-600">{p.reason}</p>
                <p className="text-xs text-stone-500 mt-1">
                  شواهد: {p.evidence_ids.map((id) => lookup[id]?.title || id).join("، ")}
                </p>
              </div>
            ))}
          </section>

          <section className="bg-white border border-stone-200 rounded-2xl p-5 mb-4 space-y-3">
            <h2 className="font-semibold">بازنویسی</h2>
            {job.match.reword.length === 0 && <p className="text-sm text-stone-500">موردی نیست.</p>}
            {job.match.reword.map((p, i) => (
              <div key={i} className="border border-stone-100 rounded-xl p-3 space-y-1">
                <p className="font-medium text-sm">{p.requirement}</p>
                {p.current_wording && <p className="text-sm text-stone-500">فعلی: {p.current_wording}</p>}
                <p className="text-sm">پیشنهاد: {p.suggested_wording}</p>
                <p className="text-sm text-stone-600">{p.reason}</p>
              </div>
            ))}
          </section>

          <section className="bg-white border border-stone-200 rounded-2xl p-5 mb-4 space-y-3">
            <h2 className="font-semibold">شکاف‌ها</h2>
            {job.match.gaps.length === 0 && <p className="text-sm text-stone-500">موردی نیست.</p>}
            {job.match.gaps.map((g, i) => (
              <div key={i} className="border border-stone-100 rounded-xl p-3">
                <p className="font-medium text-sm">
                  {g.requirement}{" "}
                  <span className="text-xs text-stone-500">({PRIORITY[g.priority] || g.priority})</span>
                </p>
                <p className="text-sm text-stone-600">{g.reason}</p>
              </div>
            ))}
          </section>
        </>
      )}

      {job?.plan && job.plan.items.length > 0 && (
        <section className="bg-white border border-stone-200 rounded-2xl p-5 space-y-3 mb-4">
          <h2 className="font-semibold">برنامه یادگیری</h2>
          {job.plan.items.map((item, i) => (
            <div key={i} className="border border-stone-100 rounded-xl p-3 space-y-1">
              <p className="font-medium text-sm">{item.requirement}</p>
              <p className="text-sm">چه یاد بگیرید: {item.what_to_learn}</p>
              <p className="text-sm">مینی‌پروژه: {item.mini_project}</p>
            </div>
          ))}
        </section>
      )}

      {job?.match && (
        <section className="bg-white border border-stone-200 rounded-2xl p-5 space-y-3 mb-4">
          <h2 className="font-semibold">بازخورد به عامل</h2>
          <p className="text-xs text-stone-500">مثلاً: این پروژه را هم انجام دادم / این مورد را کم‌رنگ کنید / مینی‌پروژه تمام شد، لینک این است.</p>
          <div className="space-y-2 max-h-56 overflow-y-auto">
            {chat.length === 0 && <p className="text-sm text-stone-500">هنوز بازخوردی نیست.</p>}
            {chat.map((m, i) => (
              <div
                key={i}
                className={`text-sm rounded-xl px-3 py-2 ${m.role === "user" ? "bg-stone-900 text-white mr-8" : "bg-stone-100 ml-8"}`}
              >
                {m.content}
              </div>
            ))}
          </div>
          <form onSubmit={onFeedback} className="flex gap-2">
            <input
              className="flex-1 rounded-lg border border-stone-300 px-3 py-2 text-sm"
              placeholder="پیام شما…"
              value={feedback}
              onChange={(e) => setFeedback(e.target.value)}
              disabled={busy}
            />
            <button disabled={busy || !feedback.trim()} className="rounded-lg bg-stone-900 text-white px-4 py-2 text-sm disabled:opacity-50">
              ارسال
            </button>
          </form>
        </section>
      )}

      {job?.match && (
        <section className="bg-white border border-stone-200 rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-semibold">رزومه متناسب</h2>
            <div className="flex gap-2">
              <button
                onClick={onResume}
                disabled={busy}
                className="rounded-lg bg-stone-900 text-white px-4 py-2 text-sm disabled:opacity-50"
              >
                ساخت رزومه
              </button>
              {job.resume && (
                <button onClick={openPdf} className="rounded-lg border border-stone-300 px-4 py-2 text-sm">
                  دانلود PDF
                </button>
              )}
            </div>
          </div>
          {!job.resume && <p className="text-sm text-stone-500">هنوز رزومه‌ای ساخته نشده. فقط موارد قابل اثبات وارد رزومه می‌شوند.</p>}
          {job.resume && (
            <article
              className="border border-stone-100 rounded-xl p-4 space-y-3"
              dir={job.resume.language === "fa" ? "rtl" : "ltr"}
            >
              <h3 className="text-lg font-bold">{job.resume.full_name}</h3>
              {job.resume.headline && <p className="text-sm text-stone-500">{job.resume.headline}</p>}
              {job.resume.summary && <p className="text-sm">{job.resume.summary}</p>}
              {job.resume.skills.length > 0 && (
                <p className="text-sm">
                  <span className="font-medium">مهارت‌ها: </span>
                  {job.resume.skills.join(" · ")}
                </p>
              )}
              {job.resume.sections.map((s, i) => (
                <div key={i}>
                  <h4 className="font-medium text-sm mb-1">{s.title}</h4>
                  <ul className="list-disc pr-5 text-sm space-y-1">
                    {s.bullets.map((b, j) => (
                      <li key={j}>{b.text}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </article>
          )}
        </section>
      )}
    </Layout>
  );
}
