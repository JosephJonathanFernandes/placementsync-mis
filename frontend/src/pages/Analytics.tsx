import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Briefcase,
  Building2,
  GraduationCap,
  Loader2,
  Repeat,
  Target,
  TrendingUp,
  Wallet,
} from "lucide-react";
import { analyticsService } from "@/services/api";
import type { AnalyticsDashboard, AnalyticsSeries } from "@/types";
import { Panel } from "@/components/Panel";

const PACKAGE_COLORS = ["#93c5fd", "#60a5fa", "#4f46e5", "#7c3aed", "#312e81"];

interface BranchRow {
  branch: string;
  average_package: number;
  highest_package: number;
  count: number;
}

interface FunnelData {
  stages: Array<{ stage: string; count: number }>;
  submissions: { pending: number; approved: number; rejected: number };
}

export function Analytics() {
  const [dashboard, setDashboard] = useState<AnalyticsDashboard | null>(null);
  const [trends, setTrends] = useState<AnalyticsSeries | null>(null);
  const [packages, setPackages] = useState<Record<string, number>>({});
  const [branches, setBranches] = useState<BranchRow[]>([]);
  const [repeat, setRepeat] = useState<Array<{ company: string; placements: number }>>([]);
  const [years, setYears] = useState<AnalyticsSeries | null>(null);
  const [funnel, setFunnel] = useState<FunnelData | null>(null);
  const [months, setMonths] = useState(12);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [dashboardRes, trendsRes, packagesRes, branchesRes, repeatRes, yearsRes, funnelRes] =
          await Promise.all([
            analyticsService.dashboard(),
            analyticsService.trends(months),
            analyticsService.packages(),
            analyticsService.branches(),
            analyticsService.repeat(),
            analyticsService.years(),
            analyticsService.funnel(),
          ]);
        if (cancelled) return;
        setDashboard(dashboardRes.data);
        setTrends(trendsRes.data);
        setPackages(packagesRes.data);
        setBranches(branchesRes.data);
        setRepeat(repeatRes.data);
        setYears(yearsRes.data);
        setFunnel(funnelRes.data);
      } catch {
        if (!cancelled) setError("Could not load analytics. Try refreshing the page.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, [months]);

  if (loading && !dashboard) {
    return (
      <div className="page">
        <Panel>
          <p className="flex items-center gap-2 text-sm text-gray-500">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading analytics…
          </p>
        </Panel>
      </div>
    );
  }

  const cards = [
    {
      label: "Total placements",
      value: dashboard?.total_placements ?? 0,
      icon: Briefcase,
      hint: `${dashboard?.unique_students_placed ?? 0} unique students`,
    },
    {
      label: "Placement rate",
      value: `${dashboard?.placement_rate ?? 0}%`,
      icon: Target,
      hint: `${dashboard?.total_students ?? 0} students on the register`,
    },
    {
      label: "Companies",
      value: dashboard?.total_companies ?? 0,
      icon: Building2,
      hint: `${repeat.length} hiring more than once`,
    },
    {
      label: "Average package",
      value: dashboard?.average_package ? `${dashboard.average_package} LPA` : "—",
      icon: Wallet,
      hint: dashboard?.highest_package ? `Highest ${dashboard.highest_package} LPA` : "No data yet",
    },
  ];

  const trendData = (trends?.labels ?? []).map((label, index) => ({
    label,
    placements: trends?.values[index] ?? 0,
  }));

  const packageData = Object.entries(packages).map(([band, count]) => ({ band, count }));

  const yearData = (years?.labels ?? []).map((label, index) => ({
    year: label,
    placements: years?.values[index] ?? 0,
  }));

  return (
    <div className="page">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Analytics</h1>
          <p className="text-sm text-gray-500">
            Everything below is computed from approved register records only.
          </p>
        </div>
        <label className="flex items-center gap-2 text-sm text-gray-600">
          Trend window
          <select
            className="input w-auto"
            value={months}
            onChange={(event) => setMonths(Number(event.target.value))}
          >
            {[6, 12, 24, 36].map((value) => (
              <option key={value} value={value}>
                {value} months
              </option>
            ))}
          </select>
        </label>
      </div>

      {error && (
        <p className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
      )}

      <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <Panel key={card.label} className="p-4">
              <div className="flex items-start justify-between">
                <div>
                  <p className="text-xs uppercase tracking-wide text-gray-500">{card.label}</p>
                  <p className="mt-1 text-2xl font-bold">{card.value}</p>
                  <p className="mt-1 text-xs text-gray-500">{card.hint}</p>
                </div>
                <div className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
                  <Icon className="h-5 w-5" />
                </div>
              </div>
            </Panel>
          );
        })}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Panel className="lg:col-span-2">
          <h2 className="mb-4 flex items-center gap-2 font-semibold">
            <TrendingUp className="h-4 w-4 text-indigo-600" /> Placement trend
          </h2>
          {trendData.length === 0 ? (
            <Empty />
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={trendData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Line
                  type="monotone"
                  dataKey="placements"
                  stroke="#4f46e5"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </Panel>

        <Panel>
          <h2 className="mb-4 font-semibold">Package distribution</h2>
          {packageData.every((row) => row.count === 0) ? (
            <Empty />
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <PieChart>
                <Pie
                  data={packageData}
                  dataKey="count"
                  nameKey="band"
                  innerRadius={50}
                  outerRadius={90}
                  paddingAngle={2}
                >
                  {packageData.map((_, index) => (
                    <Cell key={index} fill={PACKAGE_COLORS[index % PACKAGE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          )}
        </Panel>

        <Panel className="lg:col-span-2">
          <h2 className="mb-4 font-semibold">Average package by branch</h2>
          {branches.length === 0 ? (
            <Empty />
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={branches}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="branch" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} unit=" LPA" />
                <Tooltip />
                <Bar dataKey="average_package" fill="#4f46e5" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </Panel>

        <Panel>
          <h2 className="mb-4 font-semibold">Placements by year</h2>
          {yearData.length === 0 ? (
            <Empty />
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={yearData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="year" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="placements" fill="#059669" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </Panel>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Panel>
          <h2 className="mb-4 flex items-center gap-2 font-semibold">
            <Repeat className="h-4 w-4 text-indigo-600" /> Repeat recruiters
          </h2>
          {repeat.length === 0 ? (
            <Empty message="No company has hired more than once yet." />
          ) : (
            <ul className="divide-y divide-gray-100">
              {repeat.map((row) => (
                <li key={row.company} className="flex items-center justify-between py-2 text-sm">
                  <span className="font-medium">{row.company}</span>
                  <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                    {row.placements} hires
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel>
          <h2 className="mb-4 flex items-center gap-2 font-semibold">
            <GraduationCap className="h-4 w-4 text-indigo-600" /> Application funnel
          </h2>
          {!funnel ? (
            <Empty />
          ) : (
            <>
              <div className="mb-4 grid grid-cols-3 gap-2 text-center">
                {(
                  [
                    ["Pending", funnel.submissions.pending, "amber"],
                    ["Approved", funnel.submissions.approved, "emerald"],
                    ["Rejected", funnel.submissions.rejected, "red"],
                  ] as Array<[string, number, string]>
                ).map(([label, value, tone]) => (
                  <div key={label} className="rounded-lg bg-gray-50 px-2 py-3">
                    <p className="text-xs uppercase tracking-wide text-gray-500">{label}</p>
                    <p
                      className={
                        tone === "emerald"
                          ? "text-xl font-bold text-emerald-700"
                          : tone === "red"
                          ? "text-xl font-bold text-red-700"
                          : "text-xl font-bold text-amber-700"
                      }
                    >
                      {value}
                    </p>
                  </div>
                ))}
              </div>
              <ul className="space-y-2">
                {funnel.stages.map((stage) => {
                  const max = Math.max(...funnel.stages.map((row) => row.count), 1);
                  return (
                    <li key={stage.stage}>
                      <div className="mb-1 flex items-center justify-between text-xs text-gray-600">
                        <span>{stage.stage}</span>
                        <span className="font-semibold">{stage.count}</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-gray-100">
                        <div
                          className="h-full rounded-full bg-indigo-500"
                          style={{ width: `${(stage.count / max) * 100}%` }}
                        />
                      </div>
                    </li>
                  );
                })}
              </ul>
            </>
          )}
        </Panel>
      </div>
    </div>
  );
}

function Empty({ message = "No approved placements yet." }: { message?: string }) {
  return <p className="py-8 text-center text-sm text-gray-500">{message}</p>;
}
