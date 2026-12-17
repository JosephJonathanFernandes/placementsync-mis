import { useCallback, useEffect, useState } from "react";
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
  Download,
  ExternalLink,
  GraduationCap,
  Handshake,
  Landmark,
  Loader2,
  RefreshCw,
  Rocket,
  Target,
  TrendingUp,
  Users,
  Wallet,
  XCircle,
} from "lucide-react";
import { Panel } from "@/components/Panel";
import { analyticsService, reportsService } from "@/services/api";
import type { InstitutionReport as InstitutionReportData } from "@/types";

const BAND_COLORS = ["#93c5fd", "#60a5fa", "#4f46e5", "#7c3aed", "#312e81"];

function money(value: number | null | undefined): string {
  return value === null || value === undefined ? "—" : `${value} LPA`;
}

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export function InstitutionReport() {
  const [report, setReport] = useState<InstitutionReportData | null>(null);
  const [academicYear, setAcademicYear] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);
  const [pdfError, setPdfError] = useState<string | null>(null);

  const load = useCallback(async (year: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await analyticsService.institution(year || undefined);
      setReport(res.data);
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      if (err?.response?.status === 403) {
        setError("The institution report is available to placement officers only.");
      } else {
        setError(
          typeof detail === "string" ? detail : "Could not load the institution report.",
        );
      }
      setReport(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load(academicYear);
  }, [load, academicYear]);

  const downloadPdf = async () => {
    setDownloading(true);
    setPdfError(null);
    try {
      const res = await reportsService.institution(academicYear || undefined);
      downloadBlob(
        res.data as Blob,
        academicYear ? `institution_report_${academicYear}.pdf` : "institution_report.pdf",
      );
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setPdfError(typeof detail === "string" ? detail : "Could not generate the PDF report.");
    } finally {
      setDownloading(false);
    }
  };

  const packageData = report
    ? Object.entries(report.package_distribution).map(([band, count]) => ({ band, count }))
    : [];

  const branchRateData = report
    ? report.branch_stats.map((row) => ({
        branch: row.branch,
        rate: row.placement_rate,
        placed: row.placed_students,
        students: row.students,
      }))
    : [];

  return (
    <div className="page">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold">
            <Landmark className="h-6 w-6 text-indigo-600" /> Institution Report
          </h1>
          <p className="text-sm text-gray-500">
            NAAC / NIRF style placement pack. Cohort = students on the roster; only approved
            register records count as offers.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-2">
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
              {(report?.available_academic_years ?? []).map((year) => (
                <option key={year} value={year}>
                  {year}
                </option>
              ))}
            </select>
          </label>
          <button className="btn-outline" onClick={() => load(academicYear)} disabled={loading}>
            <RefreshCw className={`mr-2 h-4 w-4 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
          <button className="btn-primary" onClick={downloadPdf} disabled={downloading}>
            {downloading ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <Download className="mr-2 h-4 w-4" />
            )}
            Download PDF
          </button>
        </div>
      </div>

      {pdfError && (
        <p className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{pdfError}</p>
      )}

      {loading && !report ? (
        <Panel>
          <p className="flex items-center gap-2 text-sm text-gray-500">
            <Loader2 className="h-4 w-4 animate-spin" /> Building the institution report…
          </p>
        </Panel>
      ) : error ? (
        <Panel>
          <p className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
        </Panel>
      ) : report ? (
        <>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2 text-xs text-gray-500">
            <span>
              Scope: <span className="font-semibold text-gray-700">{report.scope}</span> · Source:{" "}
              {report.source} · Generated{" "}
              {new Date(report.generated_at).toLocaleString()}
            </span>
            <Link
              to="/stats"
              target="_blank"
              className="inline-flex items-center gap-1 font-semibold text-indigo-600 hover:text-indigo-700"
            >
              Open public stats page <ExternalLink className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                label: "Students on roster",
                value: report.total_students,
                hint: `${report.active_students} currently active`,
                icon: Users,
              },
              {
                label: "Students placed",
                value: report.placed_students,
                hint: `${report.placement_rate}% placement rate`,
                icon: Target,
              },
              {
                label: "Total offers",
                value: report.total_offers,
                hint: `${report.offers_per_student} offers per student`,
                icon: Briefcase,
              },
              {
                label: "Recruiters",
                value: report.total_recruiters,
                hint: `${report.offers_per_placed_student} offers per placed student`,
                icon: Building2,
              },
              {
                label: "Highest package",
                value: money(report.highest_package),
                hint: `${report.total_offers} approved offers`,
                icon: Award,
              },
              {
                label: "Average package",
                value: money(report.average_package),
                hint: "numeric packages only",
                icon: Wallet,
              },
              {
                label: "Median package",
                value: money(report.median_package),
                hint: "less skewed than the average",
                icon: TrendingUp,
              },
              {
                label: "Active students",
                value: report.active_students,
                hint: "roster cohort, excluding alumni",
                icon: GraduationCap,
              },
            ].map((card) => {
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

          <Panel className="mb-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <h2 className="flex items-center gap-2 font-semibold">
                <Handshake className="h-4 w-4 text-indigo-600" /> Offer outcomes
              </h2>
              <span className="text-xs text-gray-500">
                Based on approved offers in this scope · a student who accepted or joined is
                counted once in the rates
              </span>
            </div>
            {(() => {
              const lifecycle = report.offer_lifecycle;
              const statuses = [
                {
                  label: "Offered",
                  value: lifecycle.by_status.offered,
                  tone: "border-amber-200 bg-amber-50 text-amber-700",
                  icon: Clock3,
                },
                {
                  label: "Accepted",
                  value: lifecycle.by_status.accepted,
                  tone: "border-sky-200 bg-sky-50 text-sky-700",
                  icon: CheckCircle2,
                },
                {
                  label: "Declined",
                  value: lifecycle.by_status.declined,
                  tone: "border-red-200 bg-red-50 text-red-700",
                  icon: XCircle,
                },
                {
                  label: "Joined",
                  value: lifecycle.by_status.joined,
                  tone: "border-emerald-200 bg-emerald-50 text-emerald-700",
                  icon: Handshake,
                },
                {
                  label: "Revoked",
                  value: lifecycle.by_status.revoked,
                  tone: "border-gray-200 bg-gray-100 text-gray-600",
                  icon: XCircle,
                },
              ];
              return (
                <>
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                    {statuses.map((status) => {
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
                  <div className="mt-4 grid gap-3 sm:grid-cols-3">
                    <div className="rounded-lg border border-gray-200 bg-gray-50 px-4 py-3">
                      <p className="text-xs uppercase tracking-wide text-gray-500">
                        Students with offers
                      </p>
                      <p className="mt-1 text-xl font-bold">{lifecycle.students_with_offers}</p>
                      <p className="text-xs text-gray-500">
                        {lifecycle.students_accepted} accepted · {lifecycle.students_joined} joined
                      </p>
                    </div>
                    <div className="rounded-lg border border-gray-200 bg-gray-50 px-4 py-3">
                      <p className="text-xs uppercase tracking-wide text-gray-500">
                        Acceptance rate
                      </p>
                      <p className="mt-1 text-xl font-bold">{lifecycle.acceptance_rate}%</p>
                      <p className="text-xs text-gray-500">
                        students accepted or joined ÷ students with offers
                      </p>
                    </div>
                    <div className="rounded-lg border border-gray-200 bg-gray-50 px-4 py-3">
                      <p className="text-xs uppercase tracking-wide text-gray-500">Joining rate</p>
                      <p className="mt-1 text-xl font-bold">{lifecycle.joining_rate}%</p>
                      <p className="text-xs text-gray-500">
                        students joined ÷ students with offers
                      </p>
                    </div>
                  </div>
                </>
              );
            })()}
          </Panel>

          <div className="mb-6 grid gap-4 lg:grid-cols-2">
            <Panel>
              <h2 className="mb-4 font-semibold">Offers by package band</h2>
              {packageData.every((row) => row.count === 0) ? (
                <p className="text-sm text-gray-500">No numeric package data for this scope.</p>
              ) : (
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={packageData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                    <XAxis dataKey="band" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                      {packageData.map((_, index) => (
                        <Cell key={index} fill={BAND_COLORS[index % BAND_COLORS.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              )}
            </Panel>

            <Panel>
              <h2 className="mb-4 font-semibold">Placement rate by branch (%)</h2>
              {branchRateData.length === 0 ? (
                <p className="text-sm text-gray-500">No students on the roster for this scope.</p>
              ) : (
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={branchRateData} layout="vertical" margin={{ left: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                    <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 12 }} />
                    <YAxis type="category" dataKey="branch" width={80} tick={{ fontSize: 12 }} />
                    <Tooltip
                      formatter={(value: number, name: string) =>
                        name === "rate" ? [`${value}%`, "Placement rate"] : [value, name]
                      }
                    />
                    <Bar dataKey="rate" fill="#4f46e5" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </Panel>
          </div>

          <Panel className="mb-6 p-0">
            <h2 className="border-b border-gray-100 px-5 py-3 font-semibold">Branch-wise placement</h2>
            {report.branch_stats.length === 0 ? (
              <p className="px-5 py-6 text-sm text-gray-500">
                No students on the roster for this scope.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Branch</th>
                      <th>Students</th>
                      <th>Active</th>
                      <th>Placed</th>
                      <th>Rate</th>
                      <th>Offers</th>
                      <th>Highest</th>
                      <th>Average</th>
                      <th>Median</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {report.branch_stats.map((row) => (
                      <tr key={row.branch}>
                        <td className="font-medium">{row.branch}</td>
                        <td>{row.students}</td>
                        <td>{row.active_students ?? "—"}</td>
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
            )}
          </Panel>

          <div className="grid gap-4 lg:grid-cols-3">
            <Panel className="p-0 lg:col-span-2">
              <h2 className="border-b border-gray-100 px-5 py-3 font-semibold">Top recruiters</h2>
              {report.top_recruiters.length === 0 ? (
                <p className="px-5 py-6 text-sm text-gray-500">No approved offers for this scope.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Company</th>
                        <th>Offers</th>
                        <th>Unique students</th>
                        <th>Highest</th>
                        <th>Average</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                      {report.top_recruiters.map((row) => (
                        <tr key={row.company}>
                          <td className="font-medium">{row.company}</td>
                          <td>{row.offers}</td>
                          <td>{row.unique_students}</td>
                          <td>{money(row.highest_package)}</td>
                          <td>{row.average_package === undefined ? "—" : money(row.average_package)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Panel>

            <Panel>
              <h2 className="mb-4 font-semibold">Other outcomes</h2>
              <div className="space-y-3">
                {[
                  {
                    label: "Higher studies admitted",
                    value: report.outcomes.higher_studies_admitted,
                    icon: GraduationCap,
                  },
                  {
                    label: "Government jobs selected",
                    value: report.outcomes.government_jobs_selected,
                    icon: Landmark,
                  },
                  {
                    label: "Active startups",
                    value: report.outcomes.active_startups,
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
                      <span className="text-lg font-bold">{row.value}</span>
                    </div>
                  );
                })}
              </div>
              <p className="mt-4 text-xs text-gray-500">
                Counted from student-tracked higher studies, government job and entrepreneurship
                records. In a year-filtered report, only students of that academic year are counted.
              </p>
            </Panel>
          </div>
        </>
      ) : null}
    </div>
  );
}
