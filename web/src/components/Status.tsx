export function ErrorBox({ message }: { message: string }) {
  if (!message) return null;
  return (
    <p className="text-sm text-red-700 bg-red-50 border border-red-100 rounded-lg px-3 py-2 mb-4">{message}</p>
  );
}

export function StatusBox({ message }: { message: string }) {
  if (!message) return null;
  return <p className="text-sm text-stone-700 bg-stone-100 rounded-lg px-3 py-2 mb-4">{message}</p>;
}

export function Empty({ children }: { children: string }) {
  return <p className="text-sm text-stone-500">{children}</p>;
}

export function PageLoading() {
  return <div className="min-h-screen flex items-center justify-center text-stone-500">در حال بارگذاری...</div>;
}
