import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  Building2,
  CalendarClock,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock3,
  GraduationCap,
  Handshake,
  Loader2,
  RefreshCw,
  Save,
  ShieldCheck,
  Target,
  TrendingUp,
  Users,
  XCircle,
} from "lucide-react";
import { Panel } from "@/components/Panel";
import {
  OFFER_STATUSES,
  OfferStatusBadge,
  offerStatusLabel,
} from "@/components/OfferStatusBadge";
import { analyticsService, policyService, recordsService } from "@/services/api";
import type {
  OfferAnalytics,
  OfferStatus,
  OfferStatusCounts,
  PlacementPolicy,
  PlacementRecordWithDetails,
} from "@/types";

const STATUS_META: Record<
  OfferStatus,
  { label: string; tone: string; icon: typeof Clock3 }
> = {
  offered: {
    label: "Offered",
    tone: "bg-amber-50 text-amber-700 border-amber-200",
    icon: Clock3,
  },
  accepted: {
    label: "Accepted",
    tone: "bg-sky-50 text-sky-700 border-sky-200",
    icon: CheckCircle2,
  },
  declined: {
    label: "Declined",
    tone: "bg-red-50 text-red-700 border-red-200",
    icon: XCircle,
  },
  joined: {
    label: "Joined",
    tone: "bg-emerald-50 text-emerald-700 border-emerald-200",
    icon: Handshake,
  },
  revoked: {
    label: "Revoked",
    tone: "bg-gray-100 text-gray-600 border-gray-200",
    icon: AlertCircle,
  },
};

function inputValue(value: number | null | undefined): string {
  return value === null || value === undefined ? "" : String(value);
}

function parseOptionalNumber(raw: string): number | null {
  const trimmed = raw.trim();
  if (!trimmed) return null;
  const parsed = Number(trimmed);
  return Number.isFinite(parsed) ? parsed : null;
}

function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString();
}

function dateInputValue(value: string | null | undefined): string {
  if (!value) return "";
  return value.slice(0, 10);
}

function toIsoDate(value: string): string | null {
  if (!value) return null;
  return `${value}T00:00:00Z`;
}

function errorDetail(err: any, fallback: string): string {
  const detail = err?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((item: any) => item?.msg ?? "Invalid value").join("; ");
  }
  return fallback;
}

interface PolicyFormState {
  one_offer_policy: boolean;
  dream_offer_threshold: string;
  dream_offer_delta: string;
  policy_note: string;
}

function formFromPolicy(policy: PlacementPolicy | null): PolicyFormState {
  return {
    one_offer_policy: policy?.one_offer_policy ?? false,
    dream_offer_threshold: inputValue(policy?.dream_offer_threshold),
    dream_offer_delta: inputValue(policy?.dream_offer_delta),
    policy_note: policy?.policy_note ?? "",
  };
}

export function Offers() {
  const [policy, setPolicy] = useState<PlacementPolicy | null>(null);
  const [form, setForm] = useState<PolicyFormState>(formFromPolicy(null));
  const [policyLoading, setPolicyLoading] = useState(true);
  const [policySaving, setPolicySaving] = useState(false);
  const [policyError, setPolicyError] = useState<string | null>(null);
  const [policyMessage, setPolicyMessage] = useState<string | null>(null);

  const [analytics, setAnalytics] = useState<OfferAnalytics | null>(null);
  const [academicYear, setAcademicYear] = useState("");
  const [analyticsLoading, setAnalyticsLoading] = useState(true);
  const [analyticsError, setAnalyticsError] = useState<string | null>(null);

  const [records, setRecords] = useState<PlacementRecordWithDetails[]>([]);
  const [recordsLoading, setRecordsLoading] = useState(true);
  const [recordsError, setRecordsError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [rowMessage, setRowMessage] = useState<{ id: number; kind: "ok" | "error"; text: string } | null>(
    null,
  );

  const loadPolicy = useCallback(async () => {
    setPolicyLoading(true);
    setPolicyError(null);
    try {
      const res = await policyService.get();
      setPolicy(res.data);
      setForm(formFromPolicy(res.data));
    } catch (err: any) {
      setPolicyError(errorDetail(err, "Could not load the offer policy."));
    } finally {
      setPolicyLoading(false);
    }
  }, []);

  const loadAnalytics = useCallback(async (year: string) => {
    setAnalyticsLoading(true);
    setAnalyticsError(null);
    try {
      const res = await analyticsService.offers(year || undefined);
      setAnalytics(res.data);
    } catch (err: any) {
      setAnalyticsError(errorDetail(err, "Could not load offer analytics."));
    } finally {
      setAnalyticsLoading(false);
    }
  }, []);

  const loadRecords = useCallback(async () => {
    setRecordsLoading(true);
    setRecordsError(null);
    try {
      const res = await recordsService.list();
      setRecords(res.data.filter((record) => record.approval_status === "approved"));
    } catch (err: any) {
      setRecordsError(errorDetail(err, "Could not load offers from the register."));
    } finally {
      setRecordsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadPolicy();
    loadAnalytics("");
    loadRecords();
  }, [loadPolicy, loadAnalytics, loadRecords]);

  const handleSavePolicy = async (event: React.FormEvent) => {
    event.preventDefault();
    setPolicySaving(true);
    setPolicyError(null);
    setPolicyMessage(null);

    const thresholdRaw = form.dream_offer_threshold.trim();
    const deltaRaw = form.dream_offer_delta.trim();
    const threshold = parseOptionalNumber(thresholdRaw);
    const delta = parseOptionalNumber(deltaRaw);
    if (thresholdRaw && threshold === null) {
      setPolicyError("Dream-offer threshold must be a number.");
      setPolicySaving(false);
      return;
    }
    if (deltaRaw && delta === null) {
      setPolicyError("Dream-offer delta must be a number.");
      setPolicySaving(false);
      return;
    }

    try {
      const res = await policyService.update({
        one_offer_policy: form.one_offer_policy,
        dream_offer_threshold: threshold,
        dream_offer_delta: delta,
        policy_note: form.policy_note.trim() || null,
      });
      setPolicy(res.data);
      setForm(formFromPolicy(res.data));
      setPolicyMessage("Policy saved. The change is recorded in the audit log.");
    } catch (err: any) {
      setPolicyError(errorDetail(err, "Could not save the policy."));
    } finally {
      setPolicySaving(false);
    }
  };

  const handleStatusChange = async (record: PlacementRecordWithDetails, status: OfferStatus) => {
    setUpdatingId(record.id);
    setRowMessage(null);
    try {
      const res = await recordsService.updateOfferStatus(record.id, { offer_status: status });
      const updated = res.data;
      setRecords((current) =>
        current.map((item) =>
          item.id === record.id
            ? {
                ...item,
                offer_status: updated.offer_status,
                offer_deadline: updated.offer_deadline,
                joining_date: updated.joining_date,
                offer_status_note: updated.offer_status_note,
                offer_status_updated_at: updated.offer_status_updated_at,
                offer_status_updated_by: updated.offer_status_updated_by,
              }
            : item,
        ),
      );
      setRowMessage({
        id: record.id,
        kind: "ok",
        text: `Offer marked as ${offerStatusLabel(updated.offer_status).toLowerCase()}.`,
      });
      loadAnalytics(academicYear);
    } catch (err: any) {
      setRowMessage({
        id: record.id,
        kind: "error",
        text: errorDetail(err, "Could not update the offer status."),
      });
    } finally {
      setUpdatingId(null);
    }
  };

  const handleSaveDetails = async (
    record: PlacementRecordWithDetails,
    details: { offer_status: OfferStatus; offer_deadline: string; joining_date: string; note: string },
  ) => {
    setUpdatingId(record.id);
    setRowMessage(null);
    try {
      const res = await recordsService.updateOfferStatus(record.id, {
        offer_status: details.offer_status,
        offer_deadline: toIsoDate(details.offer_deadline),
        joining_date: toIsoDate(details.joining_date),
        note: details.note.trim() || null,
      });
      const updated = res.data;
      setRecords((current) =>
        current.map((item) =>
          item.id === record.id
            ? {
                ...item,
                offer_status: updated.offer_status,
                offer_deadline: updated.offer_deadline,
                joining_date: updated.joining_date,
                offer_status_note: updated.offer_status_note,
                offer_status_updated_at: updated.offer_status_updated_at,
                offer_status_updated_by: updated.offer_status_updated_by,
              }
            : item,
        ),
      );
      setExpandedId(null);
      setRowMessage({ id: record.id, kind: "ok", text: "Offer details saved." });
      loadAnalytics(academicYear);
    } catch (err: any) {
      setRowMessage({
        id: record.id,
        kind: "error",
        text: errorDetail(err, "Could not save the offer details."),
      });
    } finally {
      setUpdatingId(null);
    }
  };

  const filteredRecords = useMemo(() => {
    const query = search.trim().toLowerCase();
    return records.filter((record) => {
      if (statusFilter && record.offer_status !== statusFilter) return false;
      if (!query) return true;
      const haystack = [
        record.student_name,
        record.student_registration_number,
        record.student_branch,
        record.company_name,
        record.job_role,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return haystack.includes(query);
    });
  }, [records, search, statusFilter]);

  const lifecycle = analytics;
  const statusCounts: OfferStatusCounts = analytics?.offers_by_status ?? {
    offered: 0,
    accepted: 0,
    declined: 0,
    joined: 0,
    revoked: 0,
  };

  return (
    <div className="page">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold">
            <Handshake className="h-6 w-6 text-indigo-600" /> Offers &amp; Policy
          </h1>
          <p className="text-sm text-gray-500">
            Track every approved offer through acceptance, joining and decline. Pending submissions
            are never counted as offers.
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
              onChange={(event) => {
                const year = event.target.value;
                setAcademicYear(year);
                loadAnalytics(year);
              }}
            >
              <option value="">All years</option>
              {(analytics?.available_academic_years ?? []).map((year) => (
                <option key={year} value={year}>
                  {year}
                </option>
              ))}
            </select>
          </label>
          <button
            className="btn-outline"
            onClick={() => {
              loadPolicy();
              loadAnalytics(academicYear);
              loadRecords();
            }}
            disabled={analyticsLoading || recordsLoading || policyLoading}
          >
            <RefreshCw
              className={`mr-2 h-4 w-4 ${
                analyticsLoading || recordsLoading || policyLoading ? "animate-spin" : ""
              }`}
            />
            Refresh
          </button>
        </div>
      </div>

      {/* Policy */}
      <Panel className="mb-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 font-semibold">
              <ShieldCheck className="h-4 w-4 text-indigo-600" /> One-offer / dream-offer policy
            </h2>
            <p className="mt-1 text-sm text-gray-500">
              When enabled, a student who already holds an active offer (offered, accepted or
              joined) can only add a better one: a package at or above the dream threshold, or at
              least the delta above their current best. Declined and revoked offers do not block.
            </p>
          </div>
          <span
            className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-semibold ${
              policy?.one_offer_policy
                ? "border-indigo-200 bg-indigo-50 text-indigo-700"
                : "border-gray-200 bg-gray-100 text-gray-600"
            }`}
          >
            {policy?.one_offer_policy ? "Enforced" : "Off"}
          </span>
        </div>

        {policyLoading ? (
          <p className="mt-4 flex items-center gap-2 text-sm text-gray-500">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading policy…
          </p>
        ) : (
          <form onSubmit={handleSavePolicy} className="mt-4 grid gap-4 lg:grid-cols-4">
            <label className="flex items-start gap-3 rounded-lg border border-gray-200 bg-gray-50 px-4 py-3 lg:col-span-1">
              <input
                type="checkbox"
                className="mt-0.5 h-4 w-4 rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
                checked={form.one_offer_policy}
                onChange={(event) =>
                  setForm((current) => ({ ...current, one_offer_policy: event.target.checked }))
                }
              />
              <span>
                <span className="block text-sm font-semibold text-gray-800">Enforce one offer</span>
                <span className="mt-0.5 block text-xs text-gray-500">
                  Applies to submissions, approvals and drive applications.
                </span>
              </span>
            </label>

            <label className="block">
              <span className="mb-1 block text-sm font-medium text-gray-700">
                Dream offer threshold (LPA)
              </span>
              <input
                className="input"
                type="number"
                min={0}
                step="0.1"
                placeholder="e.g. 15"
                value={form.dream_offer_threshold}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    dream_offer_threshold: event.target.value,
                  }))
                }
              />
              <span className="mt-1 block text-xs text-gray-500">
                Any offer at or above this package is allowed.
              </span>
            </label>

            <label className="block">
              <span className="mb-1 block text-sm font-medium text-gray-700">
                Dream offer delta (LPA)
              </span>
              <input
                className="input"
                type="number"
                min={0}
                step="0.1"
                placeholder="e.g. 3"
                value={form.dream_offer_delta}
                onChange={(event) =>
                  setForm((current) => ({ ...current, dream_offer_delta: event.target.value }))
                }
              />
              <span className="mt-1 block text-xs text-gray-500">
                Or an offer at least this much above the current best.
              </span>
            </label>

            <label className="block lg:col-span-3">
              <span className="mb-1 block text-sm font-medium text-gray-700">Policy note</span>
              <input
                className="input"
                placeholder="Shown on the Offers page and in policy checks"
                value={form.policy_note}
                onChange={(event) =>
                  setForm((current) => ({ ...current, policy_note: event.target.value }))
                }
              />
            </label>

            <div className="flex flex-col justify-end gap-2 lg:col-span-1">
              <button
                type="submit"
                className="btn-primary justify-center"
                disabled={policySaving}
              >
                {policySaving ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <Save className="mr-2 h-4 w-4" />
                )}
                Save policy
              </button>
              <span className="text-xs text-gray-500">
                {policy?.updated_by
                  ? `Last changed by ${policy.updated_by}${
                      policy.updated_at ? ` on ${new Date(policy.updated_at).toLocaleString()}` : ""
                    }. Every save is audited.`
                  : "Every save is recorded in the audit log."}
              </span>
            </div>
          </form>
        )}

        {policyError && (
          <p className="mt-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{policyError}</p>
        )}
        {policyMessage && (
          <p className="mt-4 rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-700">
            {policyMessage}
          </p>
        )}
        {policy?.policy_note && (
          <p className="mt-4 rounded-md border border-indigo-100 bg-indigo-50/60 px-3 py-2 text-sm text-indigo-900">
            <span className="font-semibold">Current policy note:</span> {policy.policy_note}
          </p>
        )}
      </Panel>

      {/* Analytics */}
      {analyticsError && (
        <p className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{analyticsError}</p>
      )}

      <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          {
            label: "Total offers",
            value: lifecycle?.total_offers ?? 0,
            hint: `${lifecycle?.students_with_offers ?? 0} students hold offers`,
            icon: Handshake,
          },
          {
            label: "Acceptance rate",
            value: `${lifecycle?.acceptance_rate ?? 0}%`,
            hint: `${lifecycle?.students_accepted ?? 0} students accepted or joined`,
            icon: Target,
          },
          {
            label: "Joining rate",
            value: `${lifecycle?.joining_rate ?? 0}%`,
            hint: `${lifecycle?.students_joined ?? 0} students joined`,
            icon: GraduationCap,
          },
          {
            label: "Open offers",
            value: statusCounts.offered,
            hint: `${statusCounts.accepted} accepted · ${statusCounts.declined} declined`,
            icon: Clock3,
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
          <h2 className="font-semibold">Offer lifecycle for {analytics?.scope ?? "all years"}</h2>
          {analyticsLoading && (
            <span className="flex items-center gap-1 text-xs text-gray-500">
              <Loader2 className="h-3 w-3 animate-spin" /> Updating…
            </span>
          )}
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {OFFER_STATUSES.map((status) => {
            const meta = STATUS_META[status];
            const Icon = meta.icon;
            return (
              <div
                key={status}
                className={`rounded-lg border px-4 py-3 ${meta.tone}`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide">
                    {meta.label}
                  </span>
                  <Icon className="h-4 w-4" />
                </div>
                <p className="mt-1 text-2xl font-bold">{statusCounts[status] ?? 0}</p>
              </div>
            );
          })}
        </div>
      </Panel>

      <div className="mb-6 grid gap-4 xl:grid-cols-2">
        <Panel className="p-0">
          <h2 className="flex items-center gap-2 border-b border-gray-100 px-5 py-3 font-semibold">
            <Users className="h-4 w-4 text-indigo-600" /> Upcoming deadlines
          </h2>
          {analytics?.upcoming_deadlines.length ? (
            <div className="overflow-x-auto">
              <table className="table">
                <thead>
                  <tr>
                    <th>Student</th>
                    <th>Company</th>
                    <th>Status</th>
                    <th>Deadline</th>
                    <th>Days left</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {analytics.upcoming_deadlines.map((row) => (
                    <tr key={row.id}>
                      <td>
                        <p className="font-medium">{row.student_name ?? "—"}</p>
                        <p className="text-xs text-gray-500">
                          {row.registration_number ?? "—"}
                        </p>
                      </td>
                      <td>
                        <p className="font-medium">{row.company_name ?? "—"}</p>
                        <p className="text-xs text-gray-500">{row.package ?? "—"}</p>
                      </td>
                      <td>
                        <OfferStatusBadge status={row.offer_status} />
                      </td>
                      <td className="text-sm">{formatDate(row.offer_deadline)}</td>
                      <td>
                        <span
                          className={`inline-flex rounded-full px-2 py-0.5 text-xs font-semibold ${
                            row.days_left <= 3
                              ? "bg-red-50 text-red-700"
                              : row.days_left <= 7
                                ? "bg-amber-50 text-amber-700"
                                : "bg-emerald-50 text-emerald-700"
                          }`}
                        >
                          {row.days_left} day{row.days_left === 1 ? "" : "s"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="flex items-center gap-2 px-5 py-6 text-sm text-gray-500">
              <CalendarClock className="h-4 w-4" /> No active offers have a future deadline.
            </p>
          )}
        </Panel>

        <Panel className="p-0">
          <h2 className="flex items-center gap-2 border-b border-gray-100 px-5 py-3 font-semibold">
            <GraduationCap className="h-4 w-4 text-indigo-600" /> Offers by branch
          </h2>
          {analytics?.by_branch.length ? (
            <div className="overflow-x-auto">
              <table className="table">
                <thead>
                  <tr>
                    <th>Branch</th>
                    <th>Offers</th>
                    <th>Offered</th>
                    <th>Accepted</th>
                    <th>Declined</th>
                    <th>Joined</th>
                    <th>Acceptance</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {analytics.by_branch.map((row) => (
                    <tr key={row.branch}>
                      <td className="font-medium">{row.branch}</td>
                      <td>{row.offers}</td>
                      <td>{row.by_status.offered}</td>
                      <td>{row.by_status.accepted}</td>
                      <td>{row.by_status.declined}</td>
                      <td>{row.by_status.joined}</td>
                      <td>
                        <span className="inline-flex rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                          {row.acceptance_rate}%
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="px-5 py-6 text-sm text-gray-500">No offers in this scope.</p>
          )}
        </Panel>
      </div>

      <Panel className="mb-6 p-0">
        <h2 className="flex items-center gap-2 border-b border-gray-100 px-5 py-3 font-semibold">
          <Building2 className="h-4 w-4 text-indigo-600" /> Offers by company
        </h2>
        {analytics?.by_company.length ? (
          <div className="overflow-x-auto">
            <table className="table">
              <thead>
                <tr>
                  <th>Company</th>
                  <th>Offers</th>
                  <th>Offered</th>
                  <th>Accepted</th>
                  <th>Declined</th>
                  <th>Joined</th>
                  <th>Revoked</th>
                  <th>Acceptance</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {analytics.by_company.map((row) => (
                  <tr key={row.company}>
                    <td className="font-medium">{row.company}</td>
                    <td>{row.offers}</td>
                    <td>{row.by_status.offered}</td>
                    <td>{row.by_status.accepted}</td>
                    <td>{row.by_status.declined}</td>
                    <td>{row.by_status.joined}</td>
                    <td>{row.by_status.revoked}</td>
                    <td>
                      <span className="inline-flex rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                        {row.acceptance_rate}%
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="px-5 py-6 text-sm text-gray-500">No offers in this scope.</p>
        )}
      </Panel>

      {/* Offer list */}
      <Panel className="p-0">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-gray-100 px-5 py-3">
          <h2 className="flex items-center gap-2 font-semibold">
            <TrendingUp className="h-4 w-4 text-indigo-600" /> Offer register
            <span className="text-xs font-normal text-gray-500">
              ({filteredRecords.length} of {records.length})
            </span>
          </h2>
          <div className="flex flex-wrap items-center gap-2">
            <input
              className="input w-56 py-1.5 text-sm"
              placeholder="Search student, company…"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
            <select
              className="rounded-md border border-gray-300 bg-white px-2 py-1.5 text-sm shadow-sm focus:border-indigo-500 focus:outline-none"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
            >
              <option value="">All statuses</option>
              {OFFER_STATUSES.map((status) => (
                <option key={status} value={status}>
                  {offerStatusLabel(status)}
                </option>
              ))}
            </select>
          </div>
        </div>

        {recordsError && (
          <p className="m-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{recordsError}</p>
        )}
        {rowMessage && (
          <p
            className={`mx-4 mt-4 rounded-md px-3 py-2 text-sm ${
              rowMessage.kind === "ok"
                ? "bg-emerald-50 text-emerald-700"
                : "bg-red-50 text-red-700"
            }`}
          >
            {rowMessage.text}
          </p>
        )}

        {recordsLoading ? (
          <p className="flex items-center gap-2 px-5 py-6 text-sm text-gray-500">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading offers…
          </p>
        ) : filteredRecords.length === 0 ? (
          <p className="px-5 py-6 text-sm text-gray-500">
            {records.length === 0
              ? "No approved offers yet. Approve a submission to start tracking its offer lifecycle."
              : "No offers match the current filters."}
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="table">
              <thead>
                <tr>
                  <th>Student</th>
                  <th>Company</th>
                  <th>Role</th>
                  <th>Package</th>
                  <th>Offer status</th>
                  <th>Deadline</th>
                  <th>Joining</th>
                  <th className="text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {filteredRecords.map((record) => (
                  <OfferRow
                    key={record.id}
                    record={record}
                    updating={updatingId === record.id}
                    expanded={expandedId === record.id}
                    onToggle={() =>
                      setExpandedId((current) => (current === record.id ? null : record.id))
                    }
                    onStatusChange={(status) => handleStatusChange(record, status)}
                    onSave={(details) => handleSaveDetails(record, details)}
                  />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}

function OfferRow({
  record,
  updating,
  expanded,
  onToggle,
  onStatusChange,
  onSave,
}: {
  record: PlacementRecordWithDetails;
  updating: boolean;
  expanded: boolean;
  onToggle: () => void;
  onStatusChange: (status: OfferStatus) => void;
  onSave: (details: {
    offer_status: OfferStatus;
    offer_deadline: string;
    joining_date: string;
    note: string;
  }) => void;
}) {
  const [details, setDetails] = useState({
    offer_status: record.offer_status,
    offer_deadline: dateInputValue(record.offer_deadline),
    joining_date: dateInputValue(record.joining_date),
    note: record.offer_status_note ?? "",
  });

  useEffect(() => {
    setDetails({
      offer_status: record.offer_status,
      offer_deadline: dateInputValue(record.offer_deadline),
      joining_date: dateInputValue(record.joining_date),
      note: record.offer_status_note ?? "",
    });
  }, [
    record.offer_status,
    record.offer_deadline,
    record.joining_date,
    record.offer_status_note,
  ]);

  return (
    <>
      <tr>
        <td>
          <p className="font-medium">{record.student_name ?? "—"}</p>
          <p className="text-xs text-gray-500">
            {record.student_registration_number ?? "—"} · {record.student_branch ?? "—"}
          </p>
        </td>
        <td className="font-medium">{record.company_name ?? "—"}</td>
        <td className="text-sm">{record.job_role ?? "—"}</td>
        <td className="text-sm">{record.package ?? "—"}</td>
        <td>
          <div className="flex items-center gap-2">
            <select
              className="rounded-md border border-gray-300 bg-white px-2 py-1 text-xs shadow-sm focus:border-indigo-500 focus:outline-none"
              value={record.offer_status}
              disabled={updating}
              onChange={(event) => onStatusChange(event.target.value as OfferStatus)}
            >
              {OFFER_STATUSES.map((status) => (
                <option key={status} value={status}>
                  {offerStatusLabel(status)}
                </option>
              ))}
            </select>
            {updating && <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />}
          </div>
        </td>
        <td className="text-sm">{formatDate(record.offer_deadline)}</td>
        <td className="text-sm">{formatDate(record.joining_date)}</td>
        <td className="text-right">
          <button
            type="button"
            onClick={onToggle}
            className="inline-flex items-center gap-1 rounded-md border border-gray-300 px-2 py-1 text-xs font-medium text-gray-700 hover:bg-gray-50"
          >
            {expanded ? (
              <>
                Close <ChevronUp className="h-3.5 w-3.5" />
              </>
            ) : (
              <>
                Edit <ChevronDown className="h-3.5 w-3.5" />
              </>
            )}
          </button>
        </td>
      </tr>
      {expanded && (
        <tr className="bg-gray-50/70">
          <td colSpan={8} className="px-4 py-4">
            <div className="grid gap-3 md:grid-cols-4">
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-gray-600">Status</span>
                <select
                  className="input py-1.5 text-sm"
                  value={details.offer_status}
                  onChange={(event) =>
                    setDetails((current) => ({
                      ...current,
                      offer_status: event.target.value as OfferStatus,
                    }))
                  }
                >
                  {OFFER_STATUSES.map((status) => (
                    <option key={status} value={status}>
                      {offerStatusLabel(status)}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-gray-600">
                  Offer deadline
                </span>
                <input
                  type="date"
                  className="input py-1.5 text-sm"
                  value={details.offer_deadline}
                  onChange={(event) =>
                    setDetails((current) => ({ ...current, offer_deadline: event.target.value }))
                  }
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-gray-600">Joining date</span>
                <input
                  type="date"
                  className="input py-1.5 text-sm"
                  value={details.joining_date}
                  onChange={(event) =>
                    setDetails((current) => ({ ...current, joining_date: event.target.value }))
                  }
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-gray-600">Note</span>
                <input
                  className="input py-1.5 text-sm"
                  placeholder="e.g. Student confirmed by phone"
                  value={details.note}
                  onChange={(event) =>
                    setDetails((current) => ({ ...current, note: event.target.value }))
                  }
                />
              </label>
            </div>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs text-gray-500">
                {record.offer_status_updated_by
                  ? `Last changed by ${record.offer_status_updated_by}${
                      record.offer_status_updated_at
                        ? ` on ${new Date(record.offer_status_updated_at).toLocaleString()}`
                        : ""
                    }`
                  : "No offer changes recorded yet."}
                {" · "}Every change is written to the audit log.
              </span>
              <button
                type="button"
                className="btn-primary px-3 py-1.5 text-xs"
                disabled={updating}
                onClick={() => onSave(details)}
              >
                {updating ? (
                  <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Save className="mr-1.5 h-3.5 w-3.5" />
                )}
                Save offer
              </button>
            </div>
          </td>
        </tr>
      )}
    </>
  );
}
