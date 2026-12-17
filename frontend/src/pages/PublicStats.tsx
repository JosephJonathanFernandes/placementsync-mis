import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Award,
  Briefcase,
  Building2,
  CheckCircle2,
  Clock3,
  GraduationCap,
  Handshake,
  Landmark,
  Loader2,
  LogIn,
  Rocket,
  ShieldCheck,
  Target,
  Wallet,
  XCircle,
} from "lucide-react";
import { publicService } from "@/services/api";
import type { PublicPlacementStats } from "@/types";

const BAND_COLORS = ["#93c5fd", "#60a5fa", "#4f46e5", "#7c3aed", "#312e81"];

function money(value: number | null | undefined): string {
  return value === null || value === undefined ? "—" : `${value} LPA`;
}

export function PublicStats() {
  const [stats, setStats] = useState<PublicPlacementStats | null>(null);
  const [academicYear, setAcademicYear] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    publicService
      .placementStats(academicYear || undefined)
      .then((res) => {
        if (!cancelled) setStats(res.data);
      })
      .catch(() => {
        if (!cancelled) setError("Placement statistics are not available right now.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [academicYear]);

  const packageData = stats
    ? Object.entries(stats.package_distribution).map(([band, count]) => ({ band, count }))
    : [];

  const branchRateData = stats
    ? stats.branch_stats.map((row) => ({
        branch: row.branch,
        rate: row.placement_rate,
      }))
    : [];

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="border-b border-gray-200 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <div className="h-8 w-auto rounded-md bg-indigo-600 p-1 text-white">
              <span className="ml-1 text-sm font-bold">PS</span>
            </div>
            <span className="font-bold tracking-tight text-gray-900">PlacementSync</span>
          </div>
          <Link
            to="/login"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-indigo-600 hover:text-indigo-700"
          >
            <LogIn className="h-4 w-4" /> Staff sign in
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold tracking-tight text-gray-900">
              Placement Highlights
            </h1>
            <p className="mt-1 text-sm text-gray-500">
              Published from the official approved placement register. Aggregate numbers only — no
              student-level data appears on this page.
            </p>
          </div>
          <label className="text-sm">
            <span className="mb-1 block text-xs font-medium uppercase tracking-wide text-gray-500">
              Academic year
            </span>
            <select
              className="block rounded-md border border-gray-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              value={academicYear}
              onChange={(event) => setAcademicYear(event.target.value)}
            >
              <option value="">All years</option>
              {(stats?.available_academic_years ?? []).map((year) => (
                <option key={year} value={year}>
                  {year}
                </option>
              ))}
            </select>
          </label>
        </div>

        {loading && !stats ? (
          <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
            <p className="flex items-center gap-2 text-sm text-gray-500">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading placement statistics…
            </p>
          </div>
        ) : error ? (
          <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
            {error}
          </div>
        ) : stats ? (
          <>
            <div className="mb-2 text-xs text-gray-500">
              Scope: <span className="font-semibold text-gray-700">{stats.scope}</span> · Updated{" "}
              {new Date(stats.generated_at).toLocaleString()}
            </div>

            {stats.total_students === 0 ? (
              <div className="rounded-xl border border-gray-200 bg-white p-10 text-center shadow-sm">
                <GraduationCap className="mx-auto mb-3 h-10 w-10 text-gray-300" />
                <h2 className="text-lg font-semibold text-gray-900">No published numbers yet</h2>
                <p className="mt-1 text-sm text-gray-500">
                  Once the placement office publishes the roster and approved offers for this
                  scope, the highlights will appear here.
                </p>
              </div>
            ) : (
              <>
                <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  {[
                    {
                      label: "Placement rate",
                      value: `${stats.placement_rate}%`,
                      hint: `${stats.placed_students} of ${stats.total_students} students placed`,
                      icon: Target,
                    },
                    {
                      label: "Students placed",
                      value: stats.placed_students,
                      hint: `${stats.total_students} students in the cohort`,
                      icon: GraduationCap,
                    },
                    {
                      label: "Total offers",
                      value: stats.total_offers,
                      hint: `${stats.offers_per_student} offers per student`,
                      icon: Briefcase,
                    },
                    {
                      label: "Recruiters",
                      value: stats.total_recruiters,
                      hint: `${stats.offers_per_placed_student} offers per placed student`,
                      icon: Building2,
                    },
                    {
                      label: "Highest package",
                      value: money(stats.highest_package),
                      hint: `${stats.total_offers} approved offers`,
                      icon: Award,
                    },
                    {
                      label: "Average package",
                      value: money(stats.average_package),
                      hint: "numeric packages only",
                      icon: Wallet,
                    },
                    {
                      label: "Median package",
                      value: money(stats.median_package),
                      hint: "middle value of all offers",
                      icon: Award,
                    },
                    {
                      label: "Higher studies",
                      value: stats.outcomes.higher_studies_admitted,
                      hint: "students admitted",
                      icon: Landmark,
                    },
                  ].map((card) => {
                    const Icon = card.icon;
                    return (
                      <div
                        key={card.label}
                        className="rounded-xl border border-gray-200 bg-white p-4 shadow-sm"
                      >
                        <div className="flex items-start justify-between">
                          <div>
                            <p className="text-xs uppercase tracking-wide text-gray-500">
                              {card.label}
                            </p>
                            <p className="mt-1 text-2xl font-bold text-gray-900">{card.value}</p>
                            <p className="mt-1 text-xs text-gray-500">{card.hint}</p>
                          </div>
                          <div className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
                            <Icon className="h-5 w-5" />
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>

                <div className="mt-6 rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
                  <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                    <h2 className="flex items-center gap-2 font-semibold text-gray-900">
                      <Handshake className="h-4 w-4 text-indigo-600" /> Offer outcomes
                    </h2>
                    <span className="text-xs text-gray-500">
                      {stats.offer_lifecycle.students_with_offers} students hold approved offers ·
                      aggregate counts only
                    </span>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                    {[
                      {
                        label: "Offered",
                        value: stats.offer_lifecycle.by_status.offered,
                        tone: "border-amber-200 bg-amber-50 text-amber-700",
                        icon: Clock3,
                      },
                      {
                        label: "Accepted",
                        value: stats.offer_lifecycle.by_status.accepted,
                        tone: "border-sky-200 bg-sky-50 text-sky-700",
                        icon: CheckCircle2,
                      },
                      {
                        label: "Declined",
                        value: stats.offer_lifecycle.by_status.declined,
                        tone: "border-red-200 bg-red-50 text-red-700",
                        icon: XCircle,
                      },
                      {
                        label: "Joined",
                        value: stats.offer_lifecycle.by_status.joined,
                        tone: "border-emerald-200 bg-emerald-50 text-emerald-700",
                        icon: Handshake,
                      },
                      {
                        label: "Revoked",
                        value: stats.offer_lifecycle.by_status.revoked,
                        tone: "border-gray-200 bg-gray-100 text-gray-600",
                        icon: XCircle,
                      },
                    ].map((status) => {
                      const Icon = status.icon;
                      return (
                        <div
                          key={status.label}
                          className={`rounded-lg border px-4 py-3 ${status.tone}`}
                        >
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-semibold uppercase tracking-wide">
                              {status.label}
                            </span>
                            <Icon className="h-4 w-4" />
                          </div>
                          <p className="mt-1 text-2xl font-bold">{status.value}</p>
                        </div>
                      );
                    })}
                  </div>
                  <div className="mt-4 grid gap-3 sm:grid-cols-2">
                    <div className="rounded-lg border border-gray-200 bg-gray-50 px-4 py-3">
                      <p className="text-xs uppercase tracking-wide text-gray-500">
                        Acceptance rate
                      </p>
                      <p className="mt-1 text-xl font-bold text-gray-900">
                        {stats.offer_lifecycle.acceptance_rate}%
                      </p>
                      <p className="text-xs text-gray-500">
                        {stats.offer_lifecycle.students_accepted} students accepted or joined
                      </p>
                    </div>
                    <div className="rounded-lg border border-gray-200 bg-gray-50 px-4 py-3">
                      <p className="text-xs uppercase tracking-wide text-gray-500">Joining rate</p>
                      <p className="mt-1 text-xl font-bold text-gray-900">
                        {stats.offer_lifecycle.joining_rate}%
                      </p>
                      <p className="text-xs text-gray-500">
                        {stats.offer_lifecycle.students_joined} students joined
                      </p>
                    </div>
                  </div>
                </div>

                <div className="mt-6 grid gap-4 lg:grid-cols-2">
                  <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
                    <h2 className="mb-4 font-semibold text-gray-900">Offers by package band</h2>
                    {packageData.every((row) => row.count === 0) ? (
                      <p className="text-sm text-gray-500">
                        No numeric package data published for this scope.
                      </p>
                    ) : (
                      <ResponsiveContainer width="100%" height={260}>
                        <BarChart data={packageData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                          <XAxis dataKey="band" tick={{ fontSize: 12 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                          <Tooltip />
                          <Bar dataKey="count" name="Offers" radius={[4, 4, 0, 0]}>
                            {packageData.map((_, index) => (
                              <Cell key={index} fill={BAND_COLORS[index % BAND_COLORS.length]} />
                            ))}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    )}
                  </div>

                  <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
                    <h2 className="mb-4 font-semibold text-gray-900">
                      Placement rate by branch (%)
                    </h2>
                    {branchRateData.length === 0 ? (
                      <p className="text-sm text-gray-500">No branch data published.</p>
                    ) : (
                      <ResponsiveContainer width="100%" height={260}>
                        <BarChart data={branchRateData} layout="vertical" margin={{ left: 16 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                          <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 12 }} />
                          <YAxis
                            type="category"
                            dataKey="branch"
                            width={80}
                            tick={{ fontSize: 12 }}
                          />
                          <Tooltip
                            formatter={(value: number) => [`${value}%`, "Placement rate"]}
                          />
                          <Bar dataKey="rate" fill="#4f46e5" radius={[0, 4, 4, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    )}
                  </div>
                </div>

                <div className="mt-6 overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
                  <h2 className="border-b border-gray-100 px-5 py-3 font-semibold text-gray-900">
                    Branch-wise placement
                  </h2>
                  <div className="overflow-x-auto">
                    <table className="table">
                      <thead>
                        <tr>
                          <th>Branch</th>
                          <th>Students</th>
                          <th>Placed</th>
                          <th>Rate</th>
                          <th>Offers</th>
                          <th>Highest</th>
                          <th>Average</th>
                          <th>Median</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-100">
                        {stats.branch_stats.map((row) => (
                          <tr key={row.branch}>
                            <td className="font-medium">{row.branch}</td>
                            <td>{row.students}</td>
                            <td>{row.placed_students}</td>
                            <td>
                              <span className="inline-flex rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                                {row.placement_rate}%
                              </span>
                            </td>
                            <td>{row.offers}</td>
                            <td>{money(row.highest_package)}</td>
                            <td>{money(row.average_package)}</td>
                            <td>{money(row.median_package)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="mt-6 grid gap-4 lg:grid-cols-3">
                  <div className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm lg:col-span-2">
                    <h2 className="border-b border-gray-100 px-5 py-3 font-semibold text-gray-900">
                      Top recruiters
                    </h2>
                    {stats.top_recruiters.length === 0 ? (
                      <p className="px-5 py-6 text-sm text-gray-500">
                        No approved offers published for this scope.
                      </p>
                    ) : (
                      <div className="overflow-x-auto">
                        <table className="table">
                          <thead>
                            <tr>
                              <th>Company</th>
                              <th>Offers</th>
                              <th>Students</th>
                              <th>Highest</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-gray-100">
                            {stats.top_recruiters.map((row) => (
                              <tr key={row.company}>
                                <td className="font-medium">{row.company}</td>
                                <td>{row.offers}</td>
                                <td>{row.unique_students}</td>
                                <td>{money(row.highest_package)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>

                  <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
                    <h2 className="mb-4 font-semibold text-gray-900">Other outcomes</h2>
                    <div className="space-y-3">
                      {[
                        {
                          label: "Higher studies admitted",
                          value: stats.outcomes.higher_studies_admitted,
                          icon: GraduationCap,
                        },
                        {
                          label: "Government jobs selected",
                          value: stats.outcomes.government_jobs_selected,
                          icon: Landmark,
                        },
                        {
                          label: "Active startups",
                          value: stats.outcomes.active_startups,
                          icon: Rocket,
                        },
                      ].map((row) => {
                        const Icon = row.icon;
                        return (
                          <div
                            key={row.label}
                            className="flex items-center justify-between rounded-lg border border-gray-200 bg-gray-50 px-4 py-3"
                          >
                            <span className="flex items-center gap-2 text-sm text-gray-700">
                              <Icon className="h-4 w-4 text-indigo-600" /> {row.label}
                            </span>
                            <span className="text-lg font-bold text-gray-900">{row.value}</span>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </div>
              </>
            )}

            <p className="mt-8 flex items-start gap-2 rounded-lg border border-gray-200 bg-white px-4 py-3 text-xs text-gray-500">
              <ShieldCheck className="mt-0.5 h-4 w-4 flex-shrink-0 text-indigo-600" />
              <span>
                Only aggregate counts and rates are published here. Student names, registration
                numbers, contact details and individual offers are never exposed on this page.
                Numbers come from the approved placement register, so pending or rejected
                submissions are excluded.
              </span>
            </p>
          </>
        ) : null}
      </main>
    </div>
  );
}
