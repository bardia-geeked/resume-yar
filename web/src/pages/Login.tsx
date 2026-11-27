import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ApiError, login, setToken } from "@/lib/api";

export default function Login() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const data = await login(email, password);
      setToken(data.access_token);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "ورود ناموفق بود");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <form
        onSubmit={onSubmit}
        className="w-full max-w-sm bg-white rounded-2xl shadow-sm border border-stone-200 p-8 space-y-5"
      >
        <div>
          <h1 className="text-2xl font-bold">ورود به رزومه‌یار</h1>
          <p className="text-sm text-stone-500 mt-1">ایمیل و رمز عبور خود را وارد کنید.</p>
        </div>
        {error && (
          <p className="text-sm text-red-600 bg-red-50 border border-red-100 rounded-lg px-3 py-2">{error}</p>
        )}
        <label className="block space-y-1">
          <span className="text-sm font-medium">ایمیل</span>
          <input
            type="email"
            required
            dir="ltr"
            className="w-full rounded-lg border border-stone-300 px-3 py-2 text-left"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>
        <label className="block space-y-1">
          <span className="text-sm font-medium">رمز عبور</span>
          <input
            type="password"
            required
            minLength={8}
            dir="ltr"
            className="w-full rounded-lg border border-stone-300 px-3 py-2 text-left"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-lg bg-stone-900 text-white py-2.5 font-medium disabled:opacity-50"
        >
          {loading ? "در حال ورود..." : "ورود"}
        </button>
        <p className="text-sm text-stone-500 text-center">
          حساب ندارید؟{" "}
          <Link to="/signup" className="text-stone-900 underline">
            ثبت‌نام
          </Link>
        </p>
      </form>
    </div>
  );
}
