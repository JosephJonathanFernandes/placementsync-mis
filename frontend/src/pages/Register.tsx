import { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Loader2,
  Pencil,
  Upload,
} from "lucide-react";
import { Modal } from "@/components/Modal";
import { Panel } from "@/components/Panel";
import {
  OFFER_STATUSES,
  OFFER_STATUS_LABELS,
  OfferStatusBadge,
} from "@/components/OfferStatusBadge";
import {
  authService,
  bulkImportService,
  recordsService,
  excelService,
} from "@/services/api";
import type {
  OfferStatus,
  PlacementRecordCorrection,
  PlacementRecordWithDetails,
} from "@/types";

interface ImportResult {
  imported: number;
  skipped_duplicates: number;
  errors: string[];
  total: number;
}

interface RegisterFilters {
  company: string;
  branch: string;
  status: string;
  offer_status: string;
}

interface CorrectionForm {
  job_role: string;
  package: string;
  selection_date: string;
  status: string;
}

const EMPTY_FILTERS: RegisterFilters = {
  company: "",
  branch: "",
  status: "",
  offer_status: "",
};

function toLocalInput(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(
    date.getDate(),
  )}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function errorDetail(err: any, fallback: string): string {
  const detail = err?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0];
    if (typeof first?.msg === "string") return first.msg;
  }
  return fallback;
}

function buildParams(filters: RegisterFilters) {
  const params: Record<string, string> = {};
  if (filters.company.trim()) params.company = filters.company.trim();
  if (filters.branch.trim()) params.branch = filters.branch.trim();
  if (filters.status.trim()) params.status = filters.status.trim();
  if (filters.offer_status) params.offer_status = filters.offer_status;
  return params;
}

function formatDate(iso: string | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? iso : date.toLocaleDateString();
}

export function Register() {
  const [records, setRecords] = useState<PlacementRecordWithDetails[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [filters, setFilters] = useState<RegisterFilters>(EMPTY_FILTERS);
  const [appliedFilters, setAppliedFilters] =
    useState<RegisterFilters>(EMPTY_FILTERS);
  const [notice, setNotice] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);
  const [canEdit, setCanEdit] = useState(false);

  const [editing, setEditing] = useState<PlacementRecordWithDetails | null>(
    null,
  );
  const [editForm, setEditForm] = useState<CorrectionForm>({
    job_role: "",
    package: "",
    selection_date: "",
    status: "",
  });
  const [editInitialDate, setEditInitialDate] = useState("");
  const [editError, setEditError] = useState<string | null>(null);
  const [savingEdit, setSavingEdit] = useState(false);

  const [showImport, setShowImport] = useState(false);
  const [importCompany, setImportCompany] = useState("");
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  // Only officers and admins may correct register rows; the server enforces it.
  useEffect(() => {
    let cancelled = false;
    authService
      .me()
      .then((response) => {
        if (cancelled) return;
        const role = response.data.role;
        setCanEdit(role === "placement_officer" || role === "admin");
      })
      .catch(() => {
        // Leave corrections hidden if the role cannot be resolved.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Debounce filter edits so typing does not fire a request per keystroke.
  useEffect(() => {
    const timer = window.setTimeout(() => setAppliedFilters(filters), 300);
    return () => window.clearTimeout(timer);
  }, [filters]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setLoadError(null);
    recordsService
      .list(buildParams(appliedFilters))
      .then((response) => {
        if (!cancelled) setRecords(response.data);
      })
      .catch((err: any) => {
        if (!cancelled) {
          setLoadError(errorDetail(err, "Could not load the placement register."));
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [appliedFilters]);

  const hasActiveFilters = Boolean(
    appliedFilters.company ||
      appliedFilters.branch ||
      appliedFilters.status ||
      appliedFilters.offer_status,
  );

  const handleExport = async () => {
    setExporting(true);
    setNotice(null);
    try {
      const res = await excelService.export(buildParams(appliedFilters));
      const blob = res.data as Blob;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "placement_register.xlsx";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err: any) {
      setNotice(errorDetail(err, "Could not export the register."));
    } finally {
      setExporting(false);
    }
  };

  const downloadTemplate = async () => {
    const res = await bulkImportService.template();
    const url = URL.createObjectURL(res.data as Blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "placementsync_import_template.csv";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const handleImport = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!importFile || !importCompany.trim()) return;
    setImporting(true);
    setImportError(null);
    setImportResult(null);
    try {
      const res = await bulkImportService.csv(importCompany.trim(), importFile);
      setImportResult(res.data);
      setImportFile(null);
      const refreshed = await recordsService.list(buildParams(appliedFilters));
      setRecords(refreshed.data);
    } catch (err: any) {
      setImportError(
        errorDetail(err, "The import failed. Check the file and try again."),
      );
    } finally {
      setImporting(false);
    }
  };

  const openEdit = (record: PlacementRecordWithDetails) => {
    const initialDate = toLocalInput(record.selection_date);
    setEditing(record);
    setEditForm({
      job_role: record.job_role ?? "",
      package: record.package ?? "",
      selection_date: initialDate,
      status: record.status ?? "",
    });
    setEditInitialDate(initialDate);
    setEditError(null);
    setNotice(null);
  };

  const closeEdit = () => {
    if (savingEdit) return;
    setEditing(null);
    setEditError(null);
  };

  const saveEdit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!editing) return;

    const payload: PlacementRecordCorrection = {};
    const role = editForm.job_role.trim();
    const pkg = editForm.package.trim();
    const status = editForm.status.trim();

    if (role !== (editing.job_role ?? "")) payload.job_role = role || null;
    if (pkg !== (editing.package ?? "")) payload.package = pkg || null;
    if (status !== (editing.status ?? "")) payload.status = status;
    if (editForm.selection_date !== editInitialDate) {
      payload.selection_date = editForm.selection_date
        ? new Date(editForm.selection_date).toISOString()
        : null;
    }

    if (Object.keys(payload).length === 0) {
      setEditError("No changes to save.");
      return;
    }
    if ("status" in payload && !status) {
      setEditError("Status cannot be blank.");
      return;
    }

    setSavingEdit(true);
    setEditError(null);
    try {
      const response = await recordsService.correct(editing.id, payload);
      const updated = response.data;
      setRecords((prev) =>
        prev.map((row) => (row.id === updated.id ? updated : row)),
      );
      setEditing(null);
      setNotice(
        "Placement record updated. The change is recorded in the audit log.",
      );
    } catch (err: any) {
      setEditError(errorDetail(err, "Could not save the correction."));
    } finally {
      setSavingEdit(false);
    }
  };

  const emptyColumns = canEdit ? 10 : 9;

  return (
    <div className="page">
      <div className="mb-6 flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
        <div>
          <h1 className="text-2xl font-bold">Placement Register</h1>
          <p className="text-sm text-gray-500">
            Approved placement records. Use the Excel export to publish the
            official register; correct verified details in place and update
            offer outcomes from{" "}
            <span className="font-medium text-gray-700">Offers &amp; Policy</span>.
          </p>
        </div>
        <div className="flex items-end gap-2">
          <button
            onClick={() => setShowImport((current) => !current)}
            className="btn-outline px-4 py-2 text-sm font-semibold"
          >
            <FileSpreadsheet className="mr-2 h-4 w-4" />
            {showImport ? "Hide import" : "Bulk import"}
          </button>
          <button
            onClick={handleExport}
            disabled={exporting}
            className="btn-primary px-4 py-2 text-sm font-semibold disabled:opacity-50"
          >
            {exporting ? "Exporting..." : "Export to Excel"}
          </button>
        </div>
      </div>

      {showImport && (
        <Panel className="mb-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="font-semibold">Import a placement list</h2>
              <p className="text-sm text-gray-500">
                Uploading the file is the approval step — imported rows go
                straight to the register and are recorded in the audit log.
              </p>
            </div>
            <button
              onClick={downloadTemplate}
              className="btn-outline px-3 py-1.5 text-xs"
            >
              <Download className="mr-1 h-3 w-3" /> CSV template
            </button>
          </div>

          <form onSubmit={handleImport} className="mt-4 grid gap-3 sm:grid-cols-3">
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-gray-700">
                Company
              </span>
              <input
                className="input"
                required
                value={importCompany}
                onChange={(event) => setImportCompany(event.target.value)}
                placeholder="Acme Corp"
              />
            </label>
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-gray-700">
                CSV file
              </span>
              <input
                className="input"
                type="file"
                accept=".csv,text/csv"
                required
                onChange={(event) =>
                  setImportFile(event.target.files?.[0] ?? null)
                }
              />
            </label>
            <div className="flex items-end">
              <button
                className="btn-primary w-full justify-center"
                disabled={importing || !importFile}
              >
                {importing ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <Upload className="mr-2 h-4 w-4" />
                )}
                Import
              </button>
            </div>
          </form>

          {importError && (
            <p className="mt-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
              {importError}
            </p>
          )}

          {importResult && (
            <div className="mt-4 rounded-lg border border-gray-200 bg-gray-50 p-3 text-sm">
              <p>
                <span className="font-semibold text-emerald-700">
                  {importResult.imported} imported
                </span>
                {" · "}
                {importResult.skipped_duplicates} duplicate(s) skipped{" · "}
                {importResult.total} row(s) read
              </p>
              {importResult.errors.length > 0 && (
                <ul className="mt-2 max-h-40 space-y-1 overflow-y-auto text-xs text-amber-800">
                  {importResult.errors.map((error, index) => (
                    <li key={index}>• {error}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </Panel>
      )}

      {notice && (
        <div
          className="mb-4 flex items-start gap-2 rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-800"
          role="status"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          {notice}
        </div>
      )}
      {loadError && (
        <div
          className="mb-4 flex items-start gap-2 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700"
          role="alert"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          {loadError}
        </div>
      )}

      <Panel>
        <div className="mb-4 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
          <div className="flex flex-col">
            <label className="mb-1 text-xs font-medium text-gray-500" htmlFor="register-company">
              Company
            </label>
            <input
              id="register-company"
              className="input"
              value={filters.company}
              onChange={(e) =>
                setFilters({ ...filters, company: e.target.value })
              }
              placeholder="Search company"
            />
          </div>
          <div className="flex flex-col">
            <label className="mb-1 text-xs font-medium text-gray-500" htmlFor="register-branch">
              Branch
            </label>
            <input
              id="register-branch"
              className="input"
              value={filters.branch}
              onChange={(e) =>
                setFilters({ ...filters, branch: e.target.value })
              }
              placeholder="e.g. CSE"
            />
          </div>
          <div className="flex flex-col">
            <label className="mb-1 text-xs font-medium text-gray-500" htmlFor="register-status">
              Status
            </label>
            <input
              id="register-status"
              className="input"
              value={filters.status}
              onChange={(e) =>
                setFilters({ ...filters, status: e.target.value })
              }
              placeholder="e.g. Selected"
            />
          </div>
          <div className="flex flex-col">
            <label className="mb-1 text-xs font-medium text-gray-500" htmlFor="register-offer-status">
              Offer status
            </label>
            <select
              id="register-offer-status"
              className="input"
              value={filters.offer_status}
              onChange={(e) =>
                setFilters({ ...filters, offer_status: e.target.value })
              }
            >
              <option value="">All offer statuses</option>
              {OFFER_STATUSES.map((status: OfferStatus) => (
                <option key={status} value={status}>
                  {OFFER_STATUS_LABELS[status]}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-xs text-gray-500">
          <span>
            {loading
              ? "Loading records..."
              : `${records.length} record${records.length === 1 ? "" : "s"}`}
            {hasActiveFilters ? " matching the current filters" : ""}
          </span>
          {hasActiveFilters && (
            <button
              type="button"
              onClick={() => setFilters(EMPTY_FILTERS)}
              className="font-semibold text-indigo-600 hover:text-indigo-700"
            >
              Clear filters
            </button>
          )}
        </div>

        <div className="overflow-x-auto">
          <table className="table">
            <thead>
              <tr>
                <th>Student</th>
                <th>Reg. No.</th>
                <th>Branch</th>
                <th>Company</th>
                <th>Role</th>
                <th>CTC</th>
                <th>Date</th>
                <th>Status</th>
                <th>Offer</th>
                {canEdit && <th className="text-right">Actions</th>}
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={emptyColumns} className="h-32 text-center text-gray-500">
                    Loading…
                  </td>
                </tr>
              ) : records.length === 0 ? (
                <tr>
                  <td colSpan={emptyColumns} className="h-32 text-center text-gray-500">
                    {hasActiveFilters
                      ? "No records match these filters."
                      : "No records yet. Approve students from the review queue or import a CSV."}
                  </td>
                </tr>
              ) : (
                records.map((r) => (
                  <tr key={r.id} className="border-b border-gray-100">
                    <td>{r.student_name}</td>
                    <td className="text-sm">
                      {r.student_registration_number ?? "—"}
                    </td>
                    <td className="text-sm">{r.student_branch ?? "—"}</td>
                    <td className="font-medium">{r.company_name}</td>
                    <td className="text-sm">{r.job_role ?? "—"}</td>
                    <td className="text-sm">{r.package ?? "—"}</td>
                    <td className="text-sm">{formatDate(r.selection_date)}</td>
                    <td className="text-sm">{r.status}</td>
                    <td>
                      <OfferStatusBadge status={r.offer_status} />
                    </td>
                    {canEdit && (
                      <td className="text-right">
                        <button
                          type="button"
                          onClick={() => openEdit(r)}
                          className="inline-flex items-center gap-1 rounded-md border border-gray-200 px-2 py-1 text-xs font-semibold text-gray-600 hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-700"
                          aria-label={`Edit placement record for ${r.student_name ?? "student"}`}
                        >
                          <Pencil className="h-3 w-3" /> Edit
                        </button>
                      </td>
                    )}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Panel>

      <Modal
        open={editing !== null}
        onClose={closeEdit}
        title="Correct placement record"
        description={
          editing ? (
            <>
              Update verified details for{" "}
              <span className="font-medium text-gray-700">
                {editing.student_name ?? "student"}
              </span>{" "}
              at{" "}
              <span className="font-medium text-gray-700">
                {editing.company_name}
              </span>
              . The change is logged in the audit trail and the linked student
              is notified.
            </>
          ) : null
        }
        icon={<Pencil className="h-5 w-5" />}
        footer={
          <>
            <button
              type="button"
              className="btn-outline justify-center"
              onClick={closeEdit}
              disabled={savingEdit}
            >
              Cancel
            </button>
            <button
              type="submit"
              form="record-correction-form"
              className="btn-primary justify-center"
              disabled={savingEdit}
            >
              {savingEdit && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              Save correction
            </button>
          </>
        }
      >
        <form id="record-correction-form" onSubmit={saveEdit} className="space-y-3">
          <label className="block">
            <span className="mb-1 block text-sm font-medium text-gray-700">Role</span>
            <input
              className="input"
              value={editForm.job_role}
              onChange={(event) =>
                setEditForm({ ...editForm, job_role: event.target.value })
              }
              placeholder="e.g. Software Engineer"
            />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-gray-700">
                Package / CTC
              </span>
              <input
                className="input"
                value={editForm.package}
                onChange={(event) =>
                  setEditForm({ ...editForm, package: event.target.value })
                }
                placeholder="e.g. 12 LPA"
              />
            </label>
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-gray-700">
                Status
              </span>
              <input
                className="input"
                required
                value={editForm.status}
                onChange={(event) =>
                  setEditForm({ ...editForm, status: event.target.value })
                }
              />
            </label>
          </div>
          <label className="block">
            <span className="mb-1 block text-sm font-medium text-gray-700">
              Selection date
            </span>
            <input
              className="input"
              type="datetime-local"
              value={editForm.selection_date}
              onChange={(event) =>
                setEditForm({ ...editForm, selection_date: event.target.value })
              }
            />
          </label>
          {editError && (
            <p className="flex items-start gap-1.5 text-xs text-red-600" role="alert">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              {editError}
            </p>
          )}
        </form>
      </Modal>
    </div>
  );
}
