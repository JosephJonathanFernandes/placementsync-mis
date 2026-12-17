import { useEffect, useState } from "react";
import { Download, FileSpreadsheet, Loader2, Upload } from "lucide-react";
import { Panel } from "@/components/Panel";
import { OfferStatusBadge } from "@/components/OfferStatusBadge";
import { bulkImportService, recordsService, excelService } from "@/services/api";
import type { PlacementRecordWithDetails } from "@/types";

interface ImportResult {
  imported: number;
  skipped_duplicates: number;
  errors: string[];
  total: number;
}

export function Register() {
  const [records, setRecords] = useState<PlacementRecordWithDetails[]>([]);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({ company: "", branch: "", status: "" });
  const [exporting, setExporting] = useState(false);

  const [showImport, setShowImport] = useState(false);
  const [importCompany, setImportCompany] = useState("");
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  useEffect(() => {
    recordsService
      .list(filters)
      .then((r) => setRecords(r.data))
      .finally(() => setLoading(false));
  }, [filters.company, filters.branch, filters.status]);

  const handleExport = async () => {
    setExporting(true);
    try {
      const res = await excelService.export();
      const blob = res.data as Blob;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "placement_register.xlsx";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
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
      const refreshed = await recordsService.list(filters);
      setRecords(refreshed.data);
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setImportError(
        typeof detail === "string" ? detail : "The import failed. Check the file and try again.",
      );
    } finally {
      setImporting(false);
    }
  };

  return (
    <div className="page">
      <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4 mb-6">
        <div>
          <h1 className="text-2xl font-bold">Placement Register</h1>
          <p className="text-gray-500 text-sm">
            Approved placement records. Use the Excel export to publish the official register;
            update offer outcomes from <span className="font-medium text-gray-700">Offers &amp; Policy</span>.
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
            {exporting ? "Exporting…" : "Export to Excel"}
          </button>
        </div>
      </div>

      {showImport && (
        <Panel className="mb-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="font-semibold">Import a placement list</h2>
              <p className="text-sm text-gray-500">
                Uploading the file is the approval step — imported rows go straight to the register
                and are recorded in the audit log.
              </p>
            </div>
            <button onClick={downloadTemplate} className="btn-outline px-3 py-1.5 text-xs">
              <Download className="mr-1 h-3 w-3" /> CSV template
            </button>
          </div>

          <form onSubmit={handleImport} className="mt-4 grid gap-3 sm:grid-cols-3">
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-gray-700">Company</span>
              <input
                className="input"
                required
                value={importCompany}
                onChange={(event) => setImportCompany(event.target.value)}
                placeholder="Acme Corp"
              />
            </label>
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-gray-700">CSV file</span>
              <input
                className="input"
                type="file"
                accept=".csv,text/csv"
                required
                onChange={(event) => setImportFile(event.target.files?.[0] ?? null)}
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
            <p className="mt-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{importError}</p>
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

      <Panel>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
          <div className="flex flex-col">
            <label className="text-xs font-medium text-gray-500 mb-1">Company</label>
            <input
              className="input"
              value={filters.company}
              onChange={(e) => setFilters({ ...filters, company: e.target.value })}
            />
          </div>
          <div className="flex flex-col">
            <label className="text-xs font-medium text-gray-500 mb-1">Branch</label>
            <input
              className="input"
              value={filters.branch}
              onChange={(e) => setFilters({ ...filters, branch: e.target.value })}
            />
          </div>
          <div className="flex flex-col">
            <label className="text-xs font-medium text-gray-500 mb-1">Status</label>
            <input
              className="input"
              value={filters.status}
              onChange={(e) => setFilters({ ...filters, status: e.target.value })}
            />
          </div>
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
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={9} className="h-32 text-center text-gray-500">
                    Loading…
                  </td>
                </tr>
              ) : records.length === 0 ? (
                <tr>
                  <td colSpan={9} className="h-32 text-center text-gray-500">
                    No records yet. Approve students from the review queue or import a CSV.
                  </td>
                </tr>
              ) : (
                records.map((r) => (
                  <tr key={r.id} className="border-b border-gray-100">
                    <td>{r.student_name}</td>
                    <td className="text-sm">{r.student_registration_number ?? "—"}</td>
                    <td className="text-sm">{r.student_branch ?? "—"}</td>
                    <td className="font-medium">{r.company_name}</td>
                    <td className="text-sm">{r.job_role ?? "—"}</td>
                    <td className="text-sm">{r.package ?? "—"}</td>
                    <td className="text-sm">{r.selection_date ?? "—"}</td>
                    <td className="text-sm">{r.status}</td>
                    <td>
                      <OfferStatusBadge status={r.offer_status} />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
