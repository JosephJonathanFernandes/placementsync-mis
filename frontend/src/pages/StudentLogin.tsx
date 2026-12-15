import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { GraduationCap, Loader2 } from "lucide-react";
import { setStudentSession, studentAuthService } from "@/services/api";

type Mode = "login" | "register";

export function StudentLogin() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<Mode>("login");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [form, setForm] = useState({
    email: "",
    password: "",
    name: "",
    roll_number: "",
    branch: "",
    academic_year: "",
    cgpa: "",
    phone: "",
  });

  const update = (field: keyof typeof form) => (event: React.ChangeEvent<HTMLInputElement>) =>
    setForm((current) => ({ ...current, [field]: event.target.value }));

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    setLoading(true);

    try {
      if (mode === "register") {
        await studentAuthService.register({
          email: form.email,
          password: form.password,
          name: form.name,
          roll_number: form.roll_number,
          branch: form.branch || undefined,
          academic_year: form.academic_year || undefined,
          cgpa: form.cgpa || undefined,
          phone: form.phone || undefined,
        });
        setNotice(
          "Account created. Sign in now — the placement office must verify your roll number before you can submit a placement.",
        );
        setMode("login");
        return;
      }

      const login = await studentAuthService.login({
        email: form.email,
        password: form.password,
      });
      setStudentSession(login.data.access_token, { email: form.email });
      navigate("/student");
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setError(
        typeof detail === "string"
          ? detail
          : "Could not complete that request. Check your details and try again.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-md">
        <div className="flex items-center gap-3 mb-6">
          <div className="rounded-md bg-indigo-600 p-2 text-white">
            <GraduationCap className="h-6 w-6" />
          </div>
          <div>
            <p className="text-lg font-bold tracking-tight">PlacementSync</p>
            <p className="text-xs text-gray-500">Student portal</p>
          </div>
        </div>

        <div className="panel p-6">
          <div className="flex gap-2 mb-6">
            {(["login", "register"] as Mode[]).map((value) => (
              <button
                key={value}
                onClick={() => {
                  setMode(value);
                  setError(null);
                }}
                className={
                  mode === value
                    ? "btn-primary flex-1 justify-center"
                    : "btn-outline flex-1 justify-center"
                }
              >
                {value === "login" ? "Sign in" : "Create account"}
              </button>
            ))}
          </div>

          {error && (
            <p className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
              {error}
            </p>
          )}
          {notice && (
            <p className="mb-4 rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-700">
              {notice}
            </p>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <>
                <Field label="Full name">
                  <input className="input" required value={form.name} onChange={update("name")} />
                </Field>
                <Field label="Roll number">
                  <input
                    className="input"
                    required
                    value={form.roll_number}
                    onChange={update("roll_number")}
                    placeholder="1RV21CS001"
                  />
                </Field>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="Branch">
                    <input
                      className="input"
                      value={form.branch}
                      onChange={update("branch")}
                      placeholder="CSE"
                    />
                  </Field>
                  <Field label="Academic year">
                    <input
                      className="input"
                      value={form.academic_year}
                      onChange={update("academic_year")}
                      placeholder="2026-27"
                    />
                  </Field>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="CGPA">
                    <input
                      className="input"
                      value={form.cgpa}
                      onChange={update("cgpa")}
                      placeholder="8.4"
                    />
                  </Field>
                  <Field label="Phone">
                    <input className="input" value={form.phone} onChange={update("phone")} />
                  </Field>
                </div>
              </>
            )}

            <Field label="College email">
              <input
                className="input"
                type="email"
                required
                value={form.email}
                onChange={update("email")}
              />
            </Field>
            <Field label="Password">
              <input
                className="input"
                type="password"
                required
                minLength={6}
                value={form.password}
                onChange={update("password")}
              />
            </Field>

            <button type="submit" className="btn-primary w-full justify-center" disabled={loading}>
              {loading && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              {mode === "login" ? "Sign in" : "Create account"}
            </button>
          </form>

          <p className="mt-6 text-center text-xs text-gray-500">
            Placement office staff?{" "}
            <Link to="/login" className="font-semibold text-indigo-600 hover:text-indigo-700">
              Use the staff sign-in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium text-gray-700">{label}</span>
      {children}
    </label>
  );
}
