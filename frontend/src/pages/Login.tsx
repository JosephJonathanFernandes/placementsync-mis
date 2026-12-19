import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { authService } from "@/services/api";
import { setToken } from "@/services/api";
import { Panel } from "@/components/Panel";
import { Mail } from "lucide-react";

export function Login() {
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await authService.login({ username: identifier.trim(), password });
      setToken(res.data.access_token);
      navigate("/");
    } catch (err: any) {
      setError(
        err.response?.data?.detail || "Invalid username or password"
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page flex min-h-[calc(100vh-4rem)] items-center justify-center">
      <Panel className="w-full max-w-md">
        <div className="flex items-center gap-2 mb-6">
          <Mail className="h-6 w-6 text-indigo-600" />
          <h1 className="text-xl font-bold">PlacementSync</h1>
        </div>
        <h2 className="text-lg font-semibold mb-6">Sign in</h2>
        {error && (
          <div className="mb-4 p-3 rounded-md bg-red-50 text-red-700 text-sm">
            {error}
          </div>
        )}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="flex flex-col gap-2">
            <label className="text-sm font-medium text-gray-700" htmlFor="staff-login-identifier">
              Username or email
            </label>
            <input
              id="staff-login-identifier"
              type="text"
              className="input"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              placeholder="e.g. priya.officer or priya.officer@college.edu"
              value={identifier}
              onChange={(e) => setIdentifier(e.target.value)}
              required
            />
          </div>
          <div className="flex flex-col gap-2">
            <label className="text-sm font-medium text-gray-700">
              Password
            </label>
            <input
              type="password"
              className="input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="btn-primary w-full py-2 text-sm font-semibold disabled:opacity-50"
          >
            {loading ? "Signing in…" : "Sign in"}
          </button>
        </form>
        <p className="mt-6 text-sm text-gray-500 text-center">
          Don't have an account? Contact your administrator to create one.
        </p>
        <p className="mt-2 text-sm text-gray-500 text-center">
          Are you a student?{" "}
          <Link
            to="/student/login"
            className="font-semibold text-indigo-600 hover:text-indigo-700"
          >
            Sign in to the student portal
          </Link>
        </p>
      </Panel>
    </div>
  );
}
