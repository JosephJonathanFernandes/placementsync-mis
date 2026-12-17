import { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Download,
  FileSpreadsheet,
  GraduationCap,
  Loader2,
  Pencil,
  RefreshCw,
  Search,
  Upload,
  UserRound,
  X,
} from "lucide-react";
import { Panel } from "@/components/Panel";
import { OfferStatusBadge } from "@/components/OfferStatusBadge";
import { studentsService } from "@/services/api";
import type {
  RosterImportResult,
  StudentDetailOut,
  StudentRosterOut,
  StudentRosterUpdate,
} from "@/types";

const PAGE_SIZE = 25;

const inputClass =
  "block w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500";

function ActionBadge({ action }: { action: string }) {
  const classes =
    action === "create"
      ? "bg-emerald-50 text-emerald-700"
      : action === "update"
        ? "bg-amber-50 text-amber-700"
        : "bg-gray-100 text-gray-600";
  return (
    <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${classes}`}>
      {action}
    </span>
  );
}

function fmt(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  return String(value);
}

interface EditForm {
  name: string;
  branch: string;
  email: string;
  phone: string;
  cgpa: string;
  backlogs: string;
  academic_year: string;
  is_active: boolean;
}

function formFromDetail(detail: StudentDetailOut): EditForm {
  return {
    name: detail.name ?? "",
    branch: detail.branch ?? "",
    email: detail.email ?? "",
    phone: detail.phone ?? "",
    cgpa: detail.cgpa === null || detail.cgpa === undefined ? "" : String(detail.cgpa),
    backlogs:
      detail.backlogs === null || detail.backlogs === undefined ? "" : String(detail.backlogs),
    academic_year: detail.academic_year ?? "",
    is_active: detail.is_active,
  };
}

export function Students() {
  const [items, setItems] = useState<StudentRosterOut[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [listError, setListError] = useState<string | null>(null);
  const [page, setPage] = useState(0);

  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [branch, setBranch] = useState("");
  const [academicYear, setAcademicYear] = useState("");
  const [activeFilter, setActiveFilter] = useState("");

  // Import state
  const [showImport, setShowImport] = useState(false);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importBusy, setImportBusy] = useState<"preview" | "commit" | null>(null);
  const [importResult, setImportResult] = useState<RosterImportResult | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  // Detail drawer
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<StudentDetailOut | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<EditForm | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  // Debounce the search box so typing does not fire a request per keystroke.
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setSearch(searchInput.trim());
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    setPage(0);
  }, [search, branch, academicYear, activeFilter]);

  const loadRoster = useCallback(async () => {
    setLoading(true);
    setListError(null);
    try {
      const res = await studentsService.list({
        search: search || undefined,
        branch: branch.trim() || undefined,
        academic_year: academicYear.trim() || undefined,
        is_active: activeFilter === "" ? undefined : activeFilter === "true",
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      });
      setItems(res.data.items);
      setTotal(res.data.total);
    } catch (err: any) {
      const detailMsg = err?.response?.data?.detail;
      setListError(
        typeof detailMsg === "string" ? detailMsg : "Could not load the student roster.",
      );
    } finally {
      setLoading(false);
    }
  }, [search, branch, academicYear, activeFilter, page]);

  useEffect(() => {
    loadRoster();
  }, [loadRoster]);

  const downloadTemplate = async () => {
    try {
      const res = await studentsService.template();
      const url = URL.createObjectURL(res.data as Blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "placementsync_roster_template.csv";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch {
      setImportError("Could not download the roster template.");
    }
  };

  const runImport = async (dryRun: boolean) => {
    if (!importFile) return;
    setImportBusy(dryRun ? "preview" : "commit");
    setImportError(null);
    try {
      const res = await studentsService.importRoster(importFile, dryRun);
      setImportResult(res.data);
      if (!dryRun) {
        await loadRoster();
      }
    } catch (err: any) {
      const detailMsg = err?.response?.data?.detail;
      setImportError(
        typeof detailMsg === "string"
          ? detailMsg
          : "The roster import failed. Check the file and try again.",
      );
    } finally {
      setImportBusy(null);
    }
  };

  const openStudent = async (id: number) => {
    setSelectedId(id);
    setDetail(null);
    setDetailError(null);
    setEditing(false);
    setForm(null);
    setSaveError(null);
    setDetailLoading(true);
    try {
      const res = await studentsService.detail(id);
      setDetail(res.data);
    } catch (err: any) {
      const detailMsg = err?.response?.data?.detail;
      setDetailError(typeof detailMsg === "string" ? detailMsg : "Could not load this student.");
    } finally {
      setDetailLoading(false);
    }
  };

  const closeDrawer = () => {
    setSelectedId(null);
    setDetail(null);
    setEditing(false);
    setForm(null);
    setDetailError(null);
    setSaveError(null);
  };

  const startEdit = () => {
    if (!detail) return;
    setForm(formFromDetail(detail));
    setEditing(true);
    setSaveError(null);
  };

  const saveEdit = async () => {
    if (!detail || !form) return;
    if (!form.name.trim()) {
      setSaveError("Name cannot be empty.");
      return;
    }
    let cgpa: number | null = null;
    if (form.cgpa.trim() !== "") {
      cgpa = Number(form.cgpa);
      if (Number.isNaN(cgpa) || cgpa < 0 || cgpa > 10) {
        setSaveError("CGPA must be a number between 0 and 10.");
        return;
      }
    }
    let backlogs: number | null = null;
    if (form.backlogs.trim() !== "") {
      backlogs = Number(form.backlogs);
      if (!Number.isInteger(backlogs) || backlogs < 0) {
        setSaveError("Backlogs must be a whole number, 0 or more.");
        return;
      }
    }

    const payload: StudentRosterUpdate = {
      name: form.name.trim(),
      branch: form.branch.trim(),
      email: form.email.trim(),
      phone: form.phone.trim(),
      cgpa,
      backlogs,
      academic_year: form.academic_year.trim(),
      is_active: form.is_active,
    };

    setSaving(true);
    setSaveError(null);
    try {
      const res = await studentsService.update(detail.id, payload);
      setDetail(res.data);
      setEditing(false);
      setForm(null);
      await loadRoster();
    } catch (err: any) {
      const detailMsg = err?.response?.data?.detail;
      setSaveError(
        typeof detailMsg === "string"
          ? detailMsg
          : "Could not save the changes. Only placement officers can edit the roster.",
      );
    } finally {
      setSaving(false);
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const fromRow = total === 0 ? 0 : page * PAGE_SIZE + 1;
  const toRow = Math.min(total, (page + 1) * PAGE_SIZE);

  return (
    <div className="page">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold">
            <GraduationCap className="h-6 w-6 text-indigo-600" /> Student Roster
          </h1>
          <p className="text-sm text-gray-500">
            Master data for the placement cohort: registration number, branch, contact details,
            CGPA, backlogs and batch.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button className="btn-outline" onClick={downloadTemplate}>
            <Download className="mr-2 h-4 w-4" /> Template
          </button>
          <button
            className="btn-primary"
            onClick={() => {
              setShowImport((current) => !current);
              setImportError(null);
            }}
          >
            <Upload className="mr-2 h-4 w-4" />
            {showImport ? "Hide import" : "Import roster"}
          </button>
        </div>
      </div>

      {showImport && (
        <Panel className="mb-6">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="flex items-center gap-2 font-semibold">
              <FileSpreadsheet className="h-4 w-4 text-indigo-600" /> Import from CSV or Excel
            </h2>
            <button
              onClick={() => setShowImport(false)}
              className="text-gray-400 hover:text-gray-600"
              title="Close"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <p className="mb-4 text-sm text-gray-500">
            The roster is upserted by registration number. Blank cells never erase existing data.
            Run a preview first to see exactly what would change before committing.
          </p>

          <div className="flex flex-wrap items-end gap-3">
            <label className="text-sm">
              <span className="mb-1 block font-medium text-gray-700">Roster file</span>
              <input
                type="file"
                accept=".csv,.xlsx,.xlsm"
                onChange={(event) => {
                  setImportFile(event.target.files?.[0] ?? null);
                  setImportResult(null);
                  setImportError(null);
                }}
                className="block text-sm text-gray-700 file:mr-3 file:rounded-md file:border-0 file:bg-indigo-50 file:px-3 file:py-2 file:text-sm file:font-semibold file:text-indigo-700 hover:file:bg-indigo-100"
              />
            </label>
            <button
              className="btn-outline"
              disabled={!importFile || importBusy !== null}
              onClick={() => runImport(true)}
            >
              {importBusy === "preview" ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <Search className="mr-2 h-4 w-4" />
              )}
              Preview changes
            </button>
            <button
              className="btn-primary"
              disabled={!importFile || importBusy !== null}
              onClick={() => runImport(false)}
            >
              {importBusy === "commit" ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <CheckCircle2 className="mr-2 h-4 w-4" />
              )}
              Commit import
            </button>
          </div>

          {importError && (
            <p className="mt-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
              {importError}
            </p>
          )}

          {importResult && (
            <div className="mt-4">
              <div
                className={`mb-3 rounded-md px-3 py-2 text-sm ${
                  importResult.dry_run
                    ? "bg-indigo-50 text-indigo-800"
                    : "bg-emerald-50 text-emerald-800"
                }`}
              >
                {importResult.dry_run
                  ? "Preview only — nothing has been saved yet. Review the changes and commit when ready."
                  : "Import committed to the roster."}
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                {[
                  ["Rows in file", importResult.total_rows, "text-gray-900"],
                  ["Created", importResult.created, "text-emerald-700"],
                  ["Updated", importResult.updated, "text-amber-700"],
                  ["Unchanged", importResult.unchanged, "text-gray-600"],
                  ["Skipped", importResult.skipped, "text-red-700"],
                ].map(([label, value, color]) => (
                  <div key={String(label)} className="rounded-md border border-gray-200 bg-gray-50 p-3">
                    <p className="text-xs uppercase tracking-wide text-gray-500">{label}</p>
                    <p className={`mt-1 text-xl font-bold ${color}`}>{value}</p>
                  </div>
                ))}
              </div>

              {importResult.errors.length > 0 && (
                <div className="mt-3 rounded-md border border-amber-200 bg-amber-50 p-3">
                  <p className="mb-1 text-sm font-semibold text-amber-800">
                    {importResult.errors.length} row issue
                    {importResult.errors.length === 1 ? "" : "s"} — valid rows were still processed
                  </p>
                  <ul className="max-h-40 list-disc space-y-0.5 overflow-y-auto pl-5 text-xs text-amber-800">
                    {importResult.errors.map((error, index) => (
                      <li key={index}>{error}</li>
                    ))}
                  </ul>
                </div>
              )}

              {importResult.preview.length > 0 && (
                <div className="mt-3 overflow-x-auto rounded-md border border-gray-200">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Row</th>
                        <th>Action</th>
                        <th>Reg. No</th>
                        <th>Name</th>
                        <th>Branch</th>
                        <th>Changed fields</th>
                      </tr>
                    </thead>
                    <tbody>
                      {importResult.preview.map((row) => (
                        <tr key={`${row.row}-${row.registration_number}`}>
                          <td className="font-mono text-xs">{row.row}</td>
                          <td>
                            <ActionBadge action={row.action} />
                          </td>
                          <td className="font-mono text-xs">{row.registration_number}</td>
                          <td>{fmt(row.name)}</td>
                          <td>{fmt(row.branch)}</td>
                          <td className="text-xs text-gray-600">
                            {row.changed_fields.length ? row.changed_fields.join(", ") : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {importResult.preview_truncated && (
                    <p className="border-t border-gray-100 px-3 py-2 text-xs text-gray-500">
                      Showing the first 50 rows only.
                    </p>
                  )}
                </div>
              )}
            </div>
          )}
        </Panel>
      )}

      <Panel className="mb-4">
        <div className="grid gap-3 md:grid-cols-4">
          <label className="relative text-sm md:col-span-1">
            <span className="mb-1 block font-medium text-gray-700">Search</span>
            <Search className="pointer-events-none absolute left-3 top-[34px] h-4 w-4 text-gray-400" />
            <input
              className={`${inputClass} pl-9`}
              placeholder="Name, reg no, email, phone"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
            />
          </label>
          <label className="text-sm">
            <span className="mb-1 block font-medium text-gray-700">Branch</span>
            <input
              className={inputClass}
              placeholder="e.g. CSE"
              value={branch}
              onChange={(event) => setBranch(event.target.value)}
            />
          </label>
          <label className="text-sm">
            <span className="mb-1 block font-medium text-gray-700">Academic year</span>
            <input
              className={inputClass}
              placeholder="e.g. 2025-26"
              value={academicYear}
              onChange={(event) => setAcademicYear(event.target.value)}
            />
          </label>
          <label className="text-sm">
            <span className="mb-1 block font-medium text-gray-700">Status</span>
            <select
              className={inputClass}
              value={activeFilter}
              onChange={(event) => setActiveFilter(event.target.value)}
            >
              <option value="">All students</option>
              <option value="true">Active only</option>
              <option value="false">Inactive only</option>
            </select>
          </label>
        </div>
      </Panel>

      {listError && (
        <p className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{listError}</p>
      )}

      <Panel className="overflow-hidden p-0">
        <div className="flex items-center justify-between border-b border-gray-100 px-5 py-3">
          <h2 className="text-sm font-semibold text-gray-700">
            {total === 0 ? "No students" : `Showing ${fromRow}–${toRow} of ${total}`}
          </h2>
          <button
            onClick={loadRoster}
            disabled={loading}
            className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
        </div>

        {loading && items.length === 0 ? (
          <p className="flex items-center gap-2 px-5 py-8 text-sm text-gray-500">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading roster…
          </p>
        ) : items.length === 0 ? (
          <div className="px-5 py-10 text-center">
            <UserRound className="mx-auto mb-2 h-8 w-8 text-gray-300" />
            <p className="text-sm text-gray-500">
              {total === 0 && !search && !branch && !academicYear && !activeFilter
                ? "No students on the roster yet. Download the template and import a CSV or Excel file to get started."
                : "No students match these filters."}
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="table">
              <thead>
                <tr>
                  <th>Student</th>
                  <th>Reg. No</th>
                  <th>Branch</th>
                  <th>Year</th>
                  <th>CGPA</th>
                  <th>Backlogs</th>
                  <th>Contact</th>
                  <th>Status</th>
                  <th>Offers</th>
                  <th className="text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {items.map((student) => (
                  <tr key={student.id} className="hover:bg-gray-50">
                    <td className="font-medium">{student.name}</td>
                    <td className="font-mono text-xs">{fmt(student.registration_number)}</td>
                    <td>{fmt(student.branch)}</td>
                    <td className="text-xs">{fmt(student.academic_year)}</td>
                    <td>{student.cgpa === null ? "—" : student.cgpa}</td>
                    <td>{student.backlogs === null ? "—" : student.backlogs}</td>
                    <td className="text-xs text-gray-600">
                      <p>{student.email ?? "—"}</p>
                      <p>{student.phone ?? ""}</p>
                    </td>
                    <td>
                      <span
                        className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                          student.is_active
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-gray-100 text-gray-600"
                        }`}
                      >
                        {student.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td>{student.placement_count}</td>
                    <td className="text-right">
                      <button
                        onClick={() => openStudent(student.id)}
                        className="inline-flex items-center gap-1 rounded-md border border-gray-300 bg-white px-2.5 py-1 text-xs font-semibold text-gray-700 hover:bg-gray-50"
                      >
                        <Pencil className="h-3 w-3" /> View / edit
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {totalPages > 1 && (
          <div className="flex items-center justify-between border-t border-gray-100 px-5 py-3">
            <button
              onClick={() => setPage((current) => Math.max(0, current - 1))}
              disabled={page === 0}
              className="inline-flex items-center gap-1 rounded-md border border-gray-300 bg-white px-3 py-1.5 text-xs font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" /> Previous
            </button>
            <span className="text-xs text-gray-500">
              Page {page + 1} of {totalPages}
            </span>
            <button
              onClick={() => setPage((current) => Math.min(totalPages - 1, current + 1))}
              disabled={page >= totalPages - 1}
              className="inline-flex items-center gap-1 rounded-md border border-gray-300 bg-white px-3 py-1.5 text-xs font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-40"
            >
              Next <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        )}
      </Panel>

      {selectedId !== null && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/30" onClick={closeDrawer}>
          <aside
            className="flex h-full w-full max-w-xl flex-col overflow-y-auto bg-white shadow-xl"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="sticky top-0 z-10 flex items-center justify-between border-b border-gray-200 bg-white px-6 py-4">
              <h2 className="text-lg font-semibold">Student master data</h2>
              <button onClick={closeDrawer} className="text-gray-400 hover:text-gray-600" title="Close">
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="flex-1 px-6 py-5">
              {detailLoading ? (
                <p className="flex items-center gap-2 text-sm text-gray-500">
                  <Loader2 className="h-4 w-4 animate-spin" /> Loading student…
                </p>
              ) : detailError ? (
                <p className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{detailError}</p>
              ) : detail ? (
                <>
                  <div className="mb-5 flex items-start justify-between gap-3">
                    <div>
                      <h3 className="text-xl font-bold">{detail.name}</h3>
                      <p className="font-mono text-sm text-gray-500">
                        {detail.registration_number ?? "No registration number"}
                        {detail.branch ? ` · ${detail.branch}` : ""}
                      </p>
                      <div className="mt-2 flex flex-wrap gap-2">
                        <span
                          className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                            detail.is_active
                              ? "bg-emerald-50 text-emerald-700"
                              : "bg-gray-100 text-gray-600"
                          }`}
                        >
                          {detail.is_active ? "Active" : "Inactive"}
                        </span>
                        <span
                          className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                            detail.has_portal_account
                              ? detail.portal_verified
                                ? "bg-indigo-50 text-indigo-700"
                                : "bg-amber-50 text-amber-700"
                              : "bg-gray-100 text-gray-600"
                          }`}
                        >
                          {detail.has_portal_account
                            ? detail.portal_verified
                              ? "Portal account · verified"
                              : "Portal account · unverified"
                            : "No portal account"}
                        </span>
                      </div>
                    </div>
                    {!editing && (
                      <button className="btn-outline" onClick={startEdit}>
                        <Pencil className="mr-2 h-4 w-4" /> Edit
                      </button>
                    )}
                  </div>

                  {saveError && (
                    <p className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
                      {saveError}
                    </p>
                  )}

                  {editing && form ? (
                    <div className="mb-6 rounded-lg border border-indigo-100 bg-indigo-50/40 p-4">
                      <h4 className="mb-3 text-sm font-semibold text-gray-800">Edit master data</h4>
                      <div className="grid gap-3 sm:grid-cols-2">
                        <label className="text-sm">
                          <span className="mb-1 block font-medium text-gray-700">Full name</span>
                          <input
                            className={inputClass}
                            value={form.name}
                            onChange={(e) => setForm({ ...form, name: e.target.value })}
                          />
                        </label>
                        <label className="text-sm">
                          <span className="mb-1 block font-medium text-gray-700">Branch</span>
                          <input
                            className={inputClass}
                            value={form.branch}
                            onChange={(e) => setForm({ ...form, branch: e.target.value })}
                          />
                        </label>
                        <label className="text-sm">
                          <span className="mb-1 block font-medium text-gray-700">Email</span>
                          <input
                            type="email"
                            className={inputClass}
                            value={form.email}
                            onChange={(e) => setForm({ ...form, email: e.target.value })}
                          />
                        </label>
                        <label className="text-sm">
                          <span className="mb-1 block font-medium text-gray-700">Phone</span>
                          <input
                            className={inputClass}
                            value={form.phone}
                            onChange={(e) => setForm({ ...form, phone: e.target.value })}
                          />
                        </label>
                        <label className="text-sm">
                          <span className="mb-1 block font-medium text-gray-700">CGPA (0–10)</span>
                          <input
                            type="number"
                            step="0.01"
                            min="0"
                            max="10"
                            className={inputClass}
                            value={form.cgpa}
                            onChange={(e) => setForm({ ...form, cgpa: e.target.value })}
                          />
                        </label>
                        <label className="text-sm">
                          <span className="mb-1 block font-medium text-gray-700">Backlogs</span>
                          <input
                            type="number"
                            step="1"
                            min="0"
                            className={inputClass}
                            value={form.backlogs}
                            onChange={(e) => setForm({ ...form, backlogs: e.target.value })}
                          />
                        </label>
                        <label className="text-sm">
                          <span className="mb-1 block font-medium text-gray-700">Academic year</span>
                          <input
                            className={inputClass}
                            placeholder="e.g. 2025-26"
                            value={form.academic_year}
                            onChange={(e) => setForm({ ...form, academic_year: e.target.value })}
                          />
                        </label>
                        <label className="flex items-center gap-2 self-end pb-2 text-sm">
                          <input
                            type="checkbox"
                            className="h-4 w-4 rounded border-gray-300 text-indigo-600"
                            checked={form.is_active}
                            onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
                          />
                          <span className="font-medium text-gray-700">Currently enrolled (active)</span>
                        </label>
                      </div>
                      <div className="mt-4 flex gap-2">
                        <button className="btn-primary" onClick={saveEdit} disabled={saving}>
                          {saving && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                          Save changes
                        </button>
                        <button
                          className="btn-outline"
                          disabled={saving}
                          onClick={() => {
                            setEditing(false);
                            setForm(null);
                            setSaveError(null);
                          }}
                        >
                          Cancel
                        </button>
                      </div>
                      <p className="mt-2 text-xs text-gray-500">
                        Every edit is recorded in the audit log. Only placement officers can save.
                      </p>
                    </div>
                  ) : (
                    <dl className="mb-6 grid grid-cols-2 gap-x-4 gap-y-3 rounded-lg border border-gray-200 p-4 text-sm">
                      {[
                        ["Registration number", detail.registration_number],
                        ["Branch", detail.branch],
                        ["Academic year", detail.academic_year],
                        ["CGPA", detail.cgpa],
                        ["Backlogs", detail.backlogs],
                        ["Email", detail.email],
                        ["Phone", detail.phone],
                        ["Approved offers", detail.placement_count],
                      ].map(([label, value]) => (
                        <div key={String(label)}>
                          <dt className="text-xs uppercase tracking-wide text-gray-500">{label}</dt>
                          <dd className="mt-0.5 font-medium text-gray-900">{fmt(value)}</dd>
                        </div>
                      ))}
                    </dl>
                  )}

                  <h4 className="mb-2 text-sm font-semibold text-gray-800">
                    Placement history ({detail.placements.length})
                  </h4>
                  {detail.placements.length === 0 ? (
                    <p className="rounded-md border border-dashed border-gray-200 p-4 text-sm text-gray-500">
                      No placement records for this student yet.
                    </p>
                  ) : (
                    <div className="overflow-x-auto rounded-md border border-gray-200">
                      <table className="table">
                        <thead>
                          <tr>
                            <th>Company</th>
                            <th>Role</th>
                            <th>Package</th>
                            <th>Status</th>
                            <th>Approval</th>
                            <th>Offer</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100">
                          {detail.placements.map((placement) => (
                            <tr key={placement.id}>
                              <td>{fmt(placement.company_name)}</td>
                              <td>{fmt(placement.job_role)}</td>
                              <td>{fmt(placement.package)}</td>
                              <td>{placement.status}</td>
                              <td>
                                <span
                                  className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                                    placement.approval_status === "approved"
                                      ? "bg-emerald-50 text-emerald-700"
                                      : placement.approval_status === "rejected"
                                        ? "bg-red-50 text-red-700"
                                        : "bg-amber-50 text-amber-700"
                                  }`}
                                >
                                  {placement.approval_status}
                                </span>
                              </td>
                              <td>
                                {placement.approval_status === "approved" ? (
                                  <div>
                                    <OfferStatusBadge status={placement.offer_status} />
                                    {placement.offer_deadline && (
                                      <p className="mt-1 text-[11px] text-gray-500">
                                        by {new Date(placement.offer_deadline).toLocaleDateString()}
                                      </p>
                                    )}
                                  </div>
                                ) : (
                                  <span className="text-xs text-gray-400">—</span>
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </>
              ) : null}
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
