import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Copy,
  Loader2,
  RefreshCw,
  ShieldCheck,
  ShieldX,
} from "lucide-react";
import { Panel } from "@/components/Panel";
import { auditService } from "@/services/api";
import type { AuditLogOut, AuditVerification } from "@/types";

function shortHash(hash: string | null | undefined): string {
  if (!hash) return "—";
  return `${hash.slice(0, 10)}…${hash.slice(-6)}`;
}

export function Audit() {
  const [logs, setLogs] = useState<AuditLogOut[]>([]);
  const [summary, setSummary] = useState<Record<string, Record<string, number>>>(
    {}
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const [verification, setVerification] = useState<AuditVerification | null>(null);
  const [verifying, setVerifying] = useState(false);
  const [verifyError, setVerifyError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [logsRes, summaryRes] = await Promise.all([
        auditService.list(),
        auditService.summary(),
      ]);
      setLogs(logsRes.data);
      setSummary(summaryRes.data);
    } catch {
      setError("Could not load the audit log.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const verify = useCallback(async () => {
    setVerifying(true);
    setVerifyError(null);
    try {
      const res = await auditService.verify();
      setVerification(res.data);
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setVerifyError(
        typeof detail === "string" ? detail : "Could not verify the audit chain."
      );
      setVerification(null);
    } finally {
      setVerifying(false);
    }
  }, []);

  useEffect(() => {
    verify();
  }, [verify]);

  const copyHeadHash = async () => {
    if (!verification?.head_hash) return;
    try {
      await navigator.clipboard.writeText(verification.head_hash);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard can be unavailable (e.g. insecure origin); the hash is
      // still visible on screen, so no need to surface an error.
    }
  };

  return (
    <div className="page">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Audit Log</h1>
          <p className="text-sm text-gray-500">
            Every register change is recorded. Each entry is chained to the previous one with
            SHA-256 so edits, deletions or insertions are detectable.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button className="btn-outline" onClick={load} disabled={loading}>
            <RefreshCw className={`mr-2 h-4 w-4 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
          <button className="btn-primary" onClick={verify} disabled={verifying}>
            {verifying ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <ShieldCheck className="mr-2 h-4 w-4" />
            )}
            Verify integrity
          </button>
        </div>
      </div>

      <div className="mb-6">
        <Panel>
          <h2 className="mb-3 flex items-center gap-2 text-lg font-semibold">
            <ShieldCheck className="h-5 w-5 text-indigo-600" /> Chain integrity
          </h2>

          {verifyError && (
            <p className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{verifyError}</p>
          )}

          {!verification && verifying && (
            <p className="flex items-center gap-2 text-sm text-gray-500">
              <Loader2 className="h-4 w-4 animate-spin" /> Recomputing the hash chain…
            </p>
          )}

          {verification && (
            <>
              <div
                className={`flex flex-wrap items-start gap-3 rounded-lg border px-4 py-3 ${
                  verification.valid
                    ? "border-emerald-200 bg-emerald-50"
                    : "border-red-200 bg-red-50"
                }`}
              >
                {verification.valid ? (
                  <CheckCircle2 className="mt-0.5 h-5 w-5 flex-shrink-0 text-emerald-600" />
                ) : (
                  <ShieldX className="mt-0.5 h-5 w-5 flex-shrink-0 text-red-600" />
                )}
                <div className="min-w-0 flex-1">
                  <p
                    className={`font-semibold ${
                      verification.valid ? "text-emerald-800" : "text-red-800"
                    }`}
                  >
                    {verification.valid
                      ? "Audit chain is intact"
                      : `Audit chain broken at entry #${verification.first_invalid_id}`}
                  </p>
                  <p
                    className={`mt-0.5 text-sm ${
                      verification.valid ? "text-emerald-700" : "text-red-700"
                    }`}
                  >
                    {verification.valid
                      ? `Checked ${verification.checked_entries} of ${verification.total_entries} entries with ${verification.algorithm.toUpperCase()}. No entry was modified, deleted, inserted or reordered.`
                      : verification.reason}
                  </p>
                  {!verification.valid && (
                    <p className="mt-1 flex items-start gap-1.5 text-xs text-red-700">
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 flex-shrink-0" />
                      Entries before the break verified cleanly; entries after it were not trusted.
                      Restore from a known-good backup to recover.
                    </p>
                  )}
                </div>
              </div>

              <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-md border border-gray-200 bg-gray-50 p-3">
                  <p className="text-xs uppercase tracking-wide text-gray-500">Entries checked</p>
                  <p className="mt-1 text-lg font-bold">
                    {verification.checked_entries} / {verification.total_entries}
                  </p>
                </div>
                <div className="rounded-md border border-gray-200 bg-gray-50 p-3">
                  <p className="text-xs uppercase tracking-wide text-gray-500">Algorithm</p>
                  <p className="mt-1 font-mono text-sm font-semibold uppercase">
                    {verification.algorithm}
                  </p>
                </div>
                <div className="rounded-md border border-gray-200 bg-gray-50 p-3">
                  <p className="text-xs uppercase tracking-wide text-gray-500">First invalid entry</p>
                  <p className="mt-1 font-mono text-sm font-semibold">
                    {verification.first_invalid_id ?? "None"}
                  </p>
                </div>
                <div className="rounded-md border border-gray-200 bg-gray-50 p-3">
                  <p className="text-xs uppercase tracking-wide text-gray-500">Verified at</p>
                  <p className="mt-1 text-sm font-medium">
                    {new Date(verification.verified_at).toLocaleString()}
                  </p>
                </div>
              </div>

              <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-gray-500">
                <span className="font-semibold uppercase tracking-wide">Genesis</span>
                <code className="rounded bg-gray-100 px-1.5 py-0.5 font-mono">
                  {shortHash(verification.genesis_hash)}
                </code>
                <span className="ml-2 font-semibold uppercase tracking-wide">Head</span>
                <code
                  className="rounded bg-gray-100 px-1.5 py-0.5 font-mono"
                  title={verification.head_hash ?? undefined}
                >
                  {shortHash(verification.head_hash)}
                </code>
                {verification.head_hash && (
                  <button
                    onClick={copyHeadHash}
                    className="inline-flex items-center gap-1 text-indigo-600 hover:text-indigo-700"
                    title="Copy the current head hash as an external anchor"
                  >
                    <Copy className="h-3.5 w-3.5" /> {copied ? "Copied" : "Copy head hash"}
                  </button>
                )}
              </div>
              <p className="mt-2 text-xs text-gray-500">
                Copy the head hash and store it outside the database. Truncating the newest entries
                cannot be detected by the chain alone, but the next verification will not match a
                previously recorded head hash.
              </p>
            </>
          )}
        </Panel>
      </div>

      <div className="mb-6">
        <Panel>
          <h2 className="text-lg font-semibold mb-4">Summary</h2>
          {Object.entries(summary).length === 0 ? (
            <p className="text-gray-500">No audit activity yet.</p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {Object.entries(summary).map(([table, actions]) => (
                <div key={table} className="rounded-md border border-gray-200 bg-gray-50 p-4">
                  <h3 className="text-sm font-semibold text-gray-900 mb-2">
                    {table}
                  </h3>
                  <ul className="text-sm text-gray-600 space-y-1">
                    {Object.entries(actions).map(([action, count]) => (
                      <li key={action}>
                        {action}: <span className="font-medium">{count}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          )}
        </Panel>
      </div>

      {error && (
        <p className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
      )}

      <Panel>
        <h2 className="text-lg font-semibold mb-4">Log Entries</h2>
        <div className="overflow-x-auto">
          <table className="table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Table</th>
                <th>Record ID</th>
                <th>Action</th>
                <th>Changed By</th>
                <th>Changed At</th>
                <th>Entry hash</th>
              </tr>
            </thead>
            <tbody>
              {logs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="h-24 text-center text-gray-500">
                    No audit log entries yet.
                  </td>
                </tr>
              ) : (
                logs.map((log) => (
                  <tr key={log.id} className="border-b border-gray-100">
                    <td className="font-mono text-sm">{log.id}</td>
                    <td className="text-sm">{log.table_name}</td>
                    <td className="text-sm font-mono">
                      {log.record_id ?? "—"}
                    </td>
                    <td className="text-sm font-medium capitalize">
                      {log.action}
                    </td>
                    <td className="text-sm">{log.changed_by ?? "—"}</td>
                    <td className="text-sm font-mono text-gray-500">
                      {log.changed_at ?? "—"}
                    </td>
                    <td
                      className="font-mono text-xs text-gray-500"
                      title={log.entry_hash ?? undefined}
                    >
                      {shortHash(log.entry_hash)}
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
