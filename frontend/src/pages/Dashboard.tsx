import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  CalendarClock,
  ClipboardList,
  Handshake,
  Landmark,
  ShieldCheck,
} from "lucide-react";
import {
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Tooltip,
  Legend,
  XAxis,
  YAxis,
  CartesianGrid,
  LabelList,
} from "recharts";
import { analyticsService, recordsService, verificationService } from "@/services/api";
import type { DashboardStats, OfferAnalytics, VerificationSummary } from "@/types";
import { Panel } from "@/components/Panel";

const COLORS = ["#4f46e5", "#059669", "#d97706", "#dc2626", "#7c3aed", "#0891b2"];

function deadlineLabel(days: number): string {
  if (days <= 0) return "Due today";
  if (days === 1) return "1 day left";
  return `${days} days left`;
}

function deadlineTone(days: number): string {
  if (days <= 3) return "border-red-200 bg-red-50 text-red-700";
  if (days <= 7) return "border-amber-200 bg-amber-50 text-amber-700";
  return "border-gray-200 bg-gray-50 text-gray-600";
}

export function Dashboard() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [offers, setOffers] = useState<OfferAnalytics | null>(null);
  const [verification, setVerification] = useState<VerificationSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({
    company: "",
    branch: "",
    status: "",
    date_from: "",
    date_to: "",
  });

  useEffect(() => {
    fetchStats();
  }, [filters.company, filters.branch, filters.status, filters.date_from, filters.date_to]);

  async function fetchStats() {
    setLoading(true);
    try {
      const [statsResult, offersResult, verificationResult] = await Promise.allSettled([
        recordsService.stats({
          company: filters.company || undefined,
          branch: filters.branch || undefined,
          status: filters.status || undefined,
          date_from: filters.date_from || undefined,
          date_to: filters.date_to || undefined,
        }),
        analyticsService.offers(),
        verificationService.summary(),
      ]);

      if (statsResult.status === "fulfilled") {
        setStats(statsResult.value.data);
      } else {
        console.error("Failed to load dashboard stats", statsResult.reason);
        setStats(null);
      }
      setOffers(offersResult.status === "fulfilled" ? offersResult.value.data : null);
      setVerification(
        verificationResult.status === "fulfilled" ? verificationResult.value.data : null,
      );
    } finally {
      setLoading(false);
    }
  }

  if (loading && !stats) {
    return (
      <div className="page">
        <div className="mb-6 space-y-2">
          <div className="h-7 w-40 animate-pulse rounded bg-gray-200" />
          <div className="h-4 w-80 max-w-full animate-pulse rounded bg-gray-100" />
        </div>
        <div className="mb-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, index) => (
            <div key={index} className="panel flex animate-pulse items-start gap-3 p-4">
              <div className="h-9 w-9 rounded-lg bg-gray-100" />
              <div className="flex-1 space-y-2">
                <div className="h-3 w-24 rounded bg-gray-100" />
                <div className="h-3 w-full rounded bg-gray-50" />
              </div>
            </div>
          ))}
        </div>
        <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
          {Array.from({ length: 6 }).map((_, index) => (
            <div key={index} className="panel h-28 animate-pulse p-6">
              <div className="h-3 w-20 rounded bg-gray-100" />
              <div className="mt-4 h-7 w-12 rounded bg-gray-200" />
            </div>
          ))}
        </div>
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <div key={index} className="panel h-80 animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  const s = stats;
  if (!s) {
    return (
      <div className="page">
        <h1 className="mb-2 text-2xl font-bold">Dashboard</h1>
        <Panel className="p-6">
          <p className="text-sm text-gray-600">Unable to load dashboard statistics.</p>
          <button className="btn-outline mt-4" onClick={fetchStats}>
            Try again
          </button>
        </Panel>
      </div>
    );
  }

  const pendingVerification = verification
    ? verification.pending_submissions +
      verification.pending_offer_letters +
      verification.unverified_students
    : undefined;
  const upcomingDeadlines = offers?.upcoming_deadlines ?? [];

  return (
    <div className="page">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Dashboard</h1>
          <p className="text-sm text-gray-500">
            Placement statistics and analytics. All figures reflect human-approved records only.
          </p>
        </div>
        {loading && (
          <span className="text-xs font-medium text-gray-400" aria-live="polite">
            Updating…
          </span>
        )}
      </div>

      {/* Quick actions */}
      <div className="mb-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <QuickAction
          to="/verification"
          icon={ShieldCheck}
          title="Verification queue"
          value={pendingVerification}
          hint="Submissions, offer letters and accounts awaiting a decision"
          tone="bg-indigo-50 text-indigo-600"
        />
        <QuickAction
          to="/review"
          icon={ClipboardList}
          title="Review queue"
          value={s.pending_email_reviews}
          hint="Extracted emails waiting for officer approval"
          tone="bg-amber-50 text-amber-600"
        />
        <QuickAction
          to="/offers"
          icon={Handshake}
          title="Offers & policy"
          value={offers?.total_offers}
          hint={
            offers
              ? `${upcomingDeadlines.length} upcoming deadline${upcomingDeadlines.length === 1 ? "" : "s"} · lifecycle and one-offer policy`
              : "Offer lifecycle, deadlines and one-offer policy"
          }
          tone="bg-emerald-50 text-emerald-600"
        />
        <QuickAction
          to="/institution"
          icon={Landmark}
          title="Institution report"
          hint="Cohort KPIs, branch tables, recruiter summary and PDF pack"
          tone="bg-sky-50 text-sky-600"
        />
      </div>

      {/* Filters */}
      <div className="mb-6">
        <Panel className="p-4">
          <div className="flex flex-wrap items-end gap-4">
            <div className="flex flex-col">
              <label className="mb-1 text-xs font-medium text-gray-500" htmlFor="dash-company">
                Company
              </label>
              <input
                id="dash-company"
                className="input"
                value={filters.company}
                onChange={(e) => setFilters({ ...filters, company: e.target.value })}
                placeholder="Filter by company"
              />
            </div>
            <div className="flex flex-col">
              <label className="mb-1 text-xs font-medium text-gray-500" htmlFor="dash-branch">
                Branch
              </label>
              <input
                id="dash-branch"
                className="input"
                value={filters.branch}
                onChange={(e) => setFilters({ ...filters, branch: e.target.value })}
                placeholder="e.g. CSE"
              />
            </div>
            <div className="flex flex-col">
              <label className="mb-1 text-xs font-medium text-gray-500" htmlFor="dash-status">
                Status
              </label>
              <select
                id="dash-status"
                className="input"
                value={filters.status}
                onChange={(e) => setFilters({ ...filters, status: e.target.value })}
              >
                <option value="">All statuses</option>
                <option value="Selected">Selected</option>
                <option value="Shortlisted">Shortlisted</option>
                <option value="Offered">Offered</option>
              </select>
            </div>
            <div className="flex flex-col">
              <label className="mb-1 text-xs font-medium text-gray-500" htmlFor="dash-from">
                From date
              </label>
              <input
                id="dash-from"
                className="input"
                type="date"
                value={filters.date_from}
                onChange={(e) => setFilters({ ...filters, date_from: e.target.value })}
              />
            </div>
            <div className="flex flex-col">
              <label className="mb-1 text-xs font-medium text-gray-500" htmlFor="dash-to">
                To date
              </label>
              <input
                id="dash-to"
                className="input"
                type="date"
                value={filters.date_to}
                onChange={(e) => setFilters({ ...filters, date_to: e.target.value })}
              />
            </div>
            <button
              onClick={() => {
                setFilters({
                  company: "",
                  branch: "",
                  status: "",
                  date_from: "",
                  date_to: "",
                });
              }}
              className="btn-outline px-4 py-2 text-sm font-semibold"
            >
              Clear filters
            </button>
          </div>
        </Panel>
      </div>

      {/* Stat cards */}
      <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-6">
        <StatCard
          title="Total selected students"
          value={s.total_selected_students}
          icon="graduation-cap"
        />
        <StatCard
          title="Unique placed students"
          value={s.total_unique_placed_students}
          icon="user"
        />
        <StatCard title="Total companies" value={s.total_companies} icon="building-2" />
        <StatCard
          title="Pending reviews"
          value={s.pending_email_reviews}
          accent
          icon="clock"
        />
        <StatCard
          title="Highest package"
          value={s.highest_package ?? 0}
          suffix=" LPA"
          accent
          icon="trending-up"
        />
        <StatCard
          title="Average package"
          value={s.average_package ?? 0}
          suffix=" LPA"
          icon="file-text"
        />
      </div>

      {/* Offer deadlines */}
      {offers && (
        <Panel className="mb-6 p-5">
          <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="flex items-center gap-2 font-semibold text-gray-900">
                <CalendarClock className="h-4 w-4 text-indigo-600" /> Offer deadlines
              </h2>
              <p className="text-xs text-gray-500">
                Active offers with a future response deadline, soonest first.
              </p>
            </div>
            <Link
              to="/offers"
              className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
            >
              Offers &amp; Policy <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {upcomingDeadlines.length === 0 ? (
            <p className="text-sm text-gray-500">No upcoming offer deadlines.</p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
              {upcomingDeadlines.slice(0, 5).map((deadline) => (
                <Link
                  key={deadline.id}
                  to="/offers"
                  className="group rounded-lg border border-gray-200 p-3 transition hover:border-indigo-200 hover:bg-indigo-50/30"
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="truncate text-sm font-semibold text-gray-900">
                      {deadline.company_name ?? "Company"}
                    </p>
                    <span
                      className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${deadlineTone(deadline.days_left)}`}
                    >
                      {deadlineLabel(deadline.days_left)}
                    </span>
                  </div>
                  <p className="mt-1 truncate text-xs text-gray-600">
                    {deadline.student_name ?? "—"}
                    {deadline.registration_number ? ` · ${deadline.registration_number}` : ""}
                  </p>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-gray-500">
                    <span>{deadline.package ?? "Package n/a"}</span>
                    <span>{new Date(deadline.offer_deadline).toLocaleDateString()}</span>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </Panel>
      )}

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Branch-wise bar chart */}
        <Panel className="p-4">
          <h2 className="mb-4 text-lg font-semibold">Branch-wise Placements</h2>
          <div className="h-[300px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={s.branch_statistics}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="branch" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="count" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                <LabelList dataKey="count" position="insideTop" fill="#fff" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        {/* Company-wise bar chart */}
        <Panel className="p-4">
          <h2 className="mb-4 text-lg font-semibold">Company-wise Placements</h2>
          <div className="h-[300px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={s.company_statistics.slice(0, 10)}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="company" angle={-45} />
                <YAxis />
                <Tooltip />
                <Bar dataKey="count" fill="#059669" radius={[4, 4, 0, 0]} />
                <LabelList dataKey="count" position="insideTop" fill="#fff" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        {/* Package distribution pie chart */}
        <Panel className="p-4">
          <h2 className="mb-4 text-lg font-semibold">Package Distribution</h2>
          <div className="h-[300px]">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={s.package_distribution}
                  dataKey="count"
                  nameKey="range"
                  cx="50%"
                  cy="50%"
                  outerRadius={80}
                  fill="#8884d8"
                  labelLine={false}
                  label={({ name, percent }: any) =>
                    `${name} ${(percent * 100).toFixed(0)}%`
                  }
                >
                  {s.package_distribution.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>
    </div>
  );
}

function QuickAction({
  to,
  icon: Icon,
  title,
  value,
  hint,
  tone,
}: {
  to: string;
  icon: typeof ShieldCheck;
  title: string;
  value?: number;
  hint: string;
  tone: string;
}) {
  return (
    <Link
      to={to}
      className="group panel flex items-start gap-3 p-4 transition hover:border-indigo-200 hover:shadow-md"
    >
      <span className={`rounded-lg p-2 ${tone}`}>
        <Icon className="h-5 w-5" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex items-center justify-between gap-2">
          <span className="text-sm font-semibold text-gray-900">{title}</span>
          {typeof value === "number" && (
            <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs font-semibold text-gray-700">
              {value}
            </span>
          )}
        </span>
        <span className="mt-1 block text-xs leading-relaxed text-gray-500">{hint}</span>
      </span>
      <ArrowRight className="mt-1 h-4 w-4 shrink-0 text-gray-300 transition group-hover:translate-x-0.5 group-hover:text-indigo-500" />
    </Link>
  );
}

function StatCard({
  title,
  value,
  suffix = "",
  accent = false,
  icon = "",
}: {
  title: string;
  value: number;
  suffix?: string;
  accent?: boolean;
  icon?: string;
}) {
  return (
    <div className={`panel p-5 ${accent ? "border-indigo-100" : ""}`}>
      <p className="text-xs font-medium text-gray-500 sm:text-sm">{title}</p>
      <div className="mt-2 flex items-baseline gap-1">
        <span className={`text-2xl font-bold sm:text-3xl ${accent ? "text-indigo-600" : "text-gray-900"}`}>
          {value}
        </span>
        <span className="text-sm text-gray-500">{suffix}</span>
      </div>
    </div>
  );
}
