import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  BadgeCheck,
  CheckCircle2,
  Clock3,
  FileText,
  Loader2,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { Modal } from "@/components/Modal";
import { Panel } from "@/components/Panel";
import { verificationService } from "@/services/api";
import type {
  OfferLetter,
  StudentProfile,
  Submission,
  VerificationSummary,
} from "@/types";

type Tab = "submissions" | "letters" | "students";

interface SubmissionRow extends Submission {
  student_name: string | null;
  roll_number: string | null;
  branch: string | null;
}

type DecisionDialog =
  | { kind: "override"; row: SubmissionRow }
  | { kind: "reject"; row: SubmissionRow };

function isPolicyBlocked(row: SubmissionRow): boolean {
  return Boolean(
    row.policy && row.policy.one_offer_policy && row.policy.allowed === false,
  );
}

export function Verification() {
  const [tab, setTab] = useState<Tab>("submissions");
  const [summary, setSummary] = useState<VerificationSummary | null>(null);
  const [submissions, setSubmissions] = useState<SubmissionRow[]>([]);
  const [letters, setLetters] = useState<OfferLetter[]>([]);
  const [students, setStudents] = useState<StudentProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [dialog, setDialog] = useState<DecisionDialog | null>(null);
  const [dialogReason, setDialogReason] = useState("");
  const [dialogError, setDialogError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [summaryRes, submissionsRes, lettersRes, studentsRes] = await Promise.all([
        verificationService.summary(),
        verificationService.submissions("pending"),
        verificationService.offerLetters(),
        verificationService.students(),
      ]);
      setSummary(summaryRes.data);
      setSubmissions(submissionsRes.data);
      setLetters(lettersRes.data);
      setStudents(studentsRes.data);
    } catch {
      setError("Could not load the verification queue.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function run(key: string, action: () => Promise<unknown>) {
    setBusyId(key);
    setError(null);
    setNotice(null);
    try {
      await action();
      await load();
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setError(typeof detail === "string" ? detail : "That action failed.");
    } finally {
      setBusyId(null);
    }
  }

  function openOverride(row: SubmissionRow, detail?: string) {
    setDialog({ kind: "override", row });
    setDialogReason("");
    // The policy reason is already shown in the dialog body when the queue
    // preview flagged a block; only surface a server message when the state
    // changed between loading the queue and clicking Approve.
    setDialogError(detail ?? null);
    setError(null);
  }

  function openReject(row: SubmissionRow) {
    setDialog({ kind: "reject", row });
    setDialogReason("Rejected by placement office");
    setDialogError(null);
    setError(null);
  }

  function closeDialog() {
    if (busyId) return;
    setDialog(null);
    setDialogError(null);
    setDialogReason("");
  }

  async function approve(row: SubmissionRow, override = false, reason?: string) {
    const key = `s-${row.id}`;
    setBusyId(key);
    setError(null);
    setNotice(null);
    try {
      await verificationService.approveSubmission(row.id, override, reason);
      setDialog(null);
      setDialogError(null);
      setNotice(
        `${row.student_name ?? "Submission"} for ${row.company_name} was approved and added to the register.`,
      );
      await load();
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      const message =
        typeof detail === "string" ? detail : "That approval could not be completed.";
      if (!override && err?.response?.status === 409) {
        // The server re-checks the policy at approval time. Show the policy
        // reason and collect the audited override reason in one step.
        openOverride(row, message);
      } else if (dialog) {
        setDialogError(message);
      } else {
        setError(message);
      }
    } finally {
      setBusyId(null);
    }
  }

  async function confirmDialog() {
    if (!dialog) return;
    const reason = dialogReason.trim();
    if (!reason) {
      setDialogError(
        dialog.kind === "override"
          ? "A reason is required to override the one-offer policy. It is stored in the audit log."
          : "Please give a short reason for rejecting this submission.",
      );
      return;
    }
    setDialogError(null);
    setBusyId(`s-${dialog.row.id}`);
    try {
      if (dialog.kind === "override") {
        await verificationService.approveSubmission(dialog.row.id, true, reason);
        setNotice(
          `${dialog.row.student_name ?? "Submission"} for ${dialog.row.company_name} was approved with an audited policy override.`,
        );
      } else {
        await verificationService.rejectSubmission(dialog.row.id, reason);
        setNotice(
          `${dialog.row.company_name} for ${dialog.row.student_name ?? "student"} was rejected.`,
        );
      }
      setDialog(null);
      setDialogError(null);
      setDialogReason("");
      await load();
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setDialogError(typeof detail === "string" ? detail : "That action failed.");
    } finally {
      setBusyId(null);
    }
  }

  const cards = [
    { label: "Pending submissions", value: summary?.pending_submissions ?? 0, icon: Clock3 },
    { label: "Offer letters to check", value: summary?.pending_offer_letters ?? 0, icon: FileText },
    { label: "Students to verify", value: summary?.unverified_students ?? 0, icon: ShieldCheck },
  ];

  const tabs: Array<{ id: Tab; label: string; count: number }> = [
    { id: "submissions", label: "Student submissions", count: summary?.pending_submissions ?? 0 },
    { id: "letters", label: "Offer letters", count: summary?.pending_offer_letters ?? 0 },
    { id: "students", label: "Student accounts", count: summary?.unverified_students ?? 0 },
  ];

  const blockedCount = submissions.filter(isPolicyBlocked).length;

  return (
    <div className="page">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Verification</h1>
          <p className="text-sm text-gray-500">
            Nothing reaches the official register without an officer decision here.
          </p>
        </div>
        <button className="btn-outline" onClick={load} disabled={loading}>
          <RefreshCw className={`mr-2 h-4 w-4 ${loading ? "animate-spin" : ""}`} /> Refresh
        </button>
      </div>

      <div className="mb-6 grid gap-3 sm:grid-cols-3">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <Panel key={card.label} className="p-4">
              <div className="flex items-center gap-3">
                <div className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
                  <Icon className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-gray-500">{card.label}</p>
                  <p className="text-2xl font-bold">{card.value}</p>
                </div>
              </div>
            </Panel>
          );
        })}
      </div>

      {error && (
        <p className="mb-4 flex items-start gap-2 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          {error}
        </p>
      )}

      {notice && (
        <p className="mb-4 flex items-start gap-2 rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-700">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          {notice}
        </p>
      )}

      {tab === "submissions" && blockedCount > 0 && (
        <div className="mb-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <span>
            {blockedCount} pending submission{blockedCount === 1 ? " is" : "s are"} blocked by the
            one-offer policy. Approving {blockedCount === 1 ? "it" : "them"} requires an audited
            override reason.
          </span>
        </div>
      )}

      <div className="mb-4 flex flex-wrap gap-2">
        {tabs.map((item) => (
          <button
            key={item.id}
            onClick={() => setTab(item.id)}
            className={
              tab === item.id
                ? "inline-flex items-center gap-2 rounded-md bg-indigo-600 px-3 py-2 text-sm font-semibold text-white"
                : "inline-flex items-center gap-2 rounded-md border border-gray-300 bg-white px-3 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-50"
            }
          >
            {item.label}
            {item.count > 0 && (
              <span
                className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold ${
                  tab === item.id ? "bg-white/20 text-white" : "bg-gray-100 text-gray-600"
                }`}
              >
                {item.count}
              </span>
            )}
          </button>
        ))}
      </div>

      {loading ? (
        <Panel className="p-6">
          <p className="flex items-center gap-2 text-sm text-gray-500">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading…
          </p>
        </Panel>
      ) : (
        <>
          {tab === "submissions" && (
            <Panel className="overflow-x-auto">
              {submissions.length === 0 ? (
                <p className="p-6 text-sm text-gray-500">No submissions waiting for approval.</p>
              ) : (
                <table className="table">
                  <thead>
                    <tr>
                      <th>Student</th>
                      <th>Company</th>
                      <th>Role</th>
                      <th>Package / policy</th>
                      <th>Submitted</th>
                      <th className="text-right">Decision</th>
                    </tr>
                  </thead>
                  <tbody>
                    {submissions.map((row) => {
                      const blocked = isPolicyBlocked(row);
                      const busy = busyId === `s-${row.id}`;
                      return (
                        <tr key={row.id}>
                          <td>
                            <p className="font-medium">{row.student_name ?? "—"}</p>
                            <p className="text-xs text-gray-500">
                              {row.roll_number ?? "no roll"} {row.branch ? `· ${row.branch}` : ""}
                            </p>
                          </td>
                          <td>{row.company_name}</td>
                          <td>{row.job_role ?? "—"}</td>
                          <td>
                            <p>{row.package ?? "—"}</p>
                            {row.policy?.one_offer_policy &&
                              (row.policy.allowed ? (
                                <span
                                  className="mt-1 inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700"
                                  title={row.policy.reason}
                                >
                                  <ShieldCheck className="h-3 w-3" /> Policy OK
                                </span>
                              ) : (
                                <span
                                  className="mt-1 inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800"
                                  title={row.policy.reason}
                                >
                                  <ShieldAlert className="h-3 w-3" /> Policy block
                                </span>
                              ))}
                            {blocked && (
                              <p className="mt-1 max-w-[16rem] text-[11px] leading-snug text-amber-700">
                                {row.policy?.reason}
                              </p>
                            )}
                          </td>
                          <td className="text-xs text-gray-500">
                            {new Date(row.created_at).toLocaleDateString()}
                          </td>
                          <td className="text-right">
                            <div className="flex justify-end gap-2">
                              {blocked ? (
                                <button
                                  className="btn-outline border-amber-300 px-3 py-1 text-xs text-amber-800 hover:bg-amber-50"
                                  disabled={busy}
                                  onClick={() => openOverride(row)}
                                >
                                  {busy ? (
                                    <Loader2 className="mr-1 h-3 w-3 animate-spin" />
                                  ) : (
                                    <ShieldAlert className="mr-1 h-3 w-3" />
                                  )}
                                  Override &amp; approve
                                </button>
                              ) : (
                                <button
                                  className="btn-primary px-3 py-1 text-xs"
                                  disabled={busy}
                                  onClick={() => approve(row)}
                                >
                                  {busy ? (
                                    <Loader2 className="mr-1 h-3 w-3 animate-spin" />
                                  ) : (
                                    <CheckCircle2 className="mr-1 h-3 w-3" />
                                  )}
                                  Approve
                                </button>
                              )}
                              <button
                                className="btn-outline px-3 py-1 text-xs"
                                disabled={busy}
                                onClick={() => openReject(row)}
                              >
                                <XCircle className="mr-1 h-3 w-3" /> Reject
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </Panel>
          )}

          {tab === "letters" && (
            <Panel className="overflow-x-auto">
              {letters.length === 0 ? (
                <p className="p-6 text-sm text-gray-500">No offer letters uploaded.</p>
              ) : (
                <table className="table">
                  <thead>
                    <tr>
                      <th>Student</th>
                      <th>Company</th>
                      <th>File</th>
                      <th>Code</th>
                      <th>Status</th>
                      <th className="text-right">Decision</th>
                    </tr>
                  </thead>
                  <tbody>
                    {letters.map((letter) => (
                      <tr key={letter.id}>
                        <td>
                          <p className="font-medium">{letter.student_name ?? "—"}</p>
                          <p className="text-xs text-gray-500">{letter.roll_number ?? ""}</p>
                        </td>
                        <td>{letter.company_name}</td>
                        <td className="text-xs text-gray-500">{letter.file_name}</td>
                        <td className="font-mono text-xs">{letter.verification_code.slice(0, 8)}…</td>
                        <td>
                          {letter.is_verified ? (
                            <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                              <BadgeCheck className="h-3 w-3" /> Verified
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-700">
                              <Clock3 className="h-3 w-3" /> Pending
                            </span>
                          )}
                        </td>
                        <td className="text-right">
                          {!letter.is_verified && (
                            <div className="flex justify-end gap-2">
                              <button
                                className="btn-primary px-3 py-1 text-xs"
                                disabled={busyId === `l-${letter.id}`}
                                onClick={() =>
                                  run(`l-${letter.id}`, () =>
                                    verificationService.verifyLetter(letter.id),
                                  )
                                }
                              >
                                Verify
                              </button>
                              <button
                                className="btn-outline px-3 py-1 text-xs"
                                disabled={busyId === `l-${letter.id}`}
                                onClick={() =>
                                  run(`l-${letter.id}`, () =>
                                    verificationService.rejectLetter(
                                      letter.id,
                                      "Document could not be validated",
                                    ),
                                  )
                                }
                              >
                                Reject
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </Panel>
          )}

          {tab === "students" && (
            <Panel className="overflow-x-auto">
              {students.length === 0 ? (
                <p className="p-6 text-sm text-gray-500">No student accounts registered yet.</p>
              ) : (
                <table className="table">
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Roll number</th>
                      <th>Branch</th>
                      <th>CGPA</th>
                      <th>Status</th>
                      <th className="text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {students.map((student) => (
                      <tr key={student.id}>
                        <td>
                          <p className="font-medium">{student.name}</p>
                          <p className="text-xs text-gray-500">{student.email}</p>
                        </td>
                        <td>{student.roll_number}</td>
                        <td>{student.branch ?? "—"}</td>
                        <td>{student.cgpa ?? "—"}</td>
                        <td>
                          {student.is_verified ? (
                            <span className="text-xs font-medium text-emerald-700">Verified</span>
                          ) : (
                            <span className="text-xs font-medium text-amber-700">Unverified</span>
                          )}
                        </td>
                        <td className="text-right">
                          <button
                            className={
                              student.is_verified
                                ? "btn-outline px-3 py-1 text-xs"
                                : "btn-primary px-3 py-1 text-xs"
                            }
                            disabled={busyId === `u-${student.id}`}
                            onClick={() =>
                              run(`u-${student.id}`, () =>
                                verificationService.verifyStudent(student.id, !student.is_verified),
                              )
                            }
                          >
                            {student.is_verified ? "Remove verification" : "Verify"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </Panel>
          )}
        </>
      )}

      <Modal
        open={dialog !== null}
        onClose={closeDialog}
        title={
          dialog?.kind === "override"
            ? "Override the one-offer policy?"
            : "Reject this submission?"
        }
        tone={dialog?.kind === "override" ? "amber" : "red"}
        icon={
          dialog?.kind === "override" ? (
            <ShieldAlert className="h-5 w-5" />
          ) : (
            <XCircle className="h-5 w-5" />
          )
        }
        description={
          dialog ? (
            <>
              <span className="font-medium text-gray-700">{dialog.row.company_name}</span> for{" "}
              {dialog.row.student_name ?? "unknown student"}
              {dialog.row.roll_number ? ` (${dialog.row.roll_number})` : ""}
              {dialog.kind === "override" ? (
                <span className="mt-2 block rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                  {dialog.row.policy?.reason ||
                    "The one-offer policy blocks this approval."}
                </span>
              ) : (
                <span className="mt-2 block">
                  The submission leaves the verification queue and is marked rejected. The reason
                  is stored in the audit log.
                </span>
              )}
            </>
          ) : null
        }
        footer={
          <>
            <button
              type="button"
              className="btn-outline justify-center"
              onClick={closeDialog}
              disabled={Boolean(busyId)}
            >
              Cancel
            </button>
            <button
              type="button"
              className={
                dialog?.kind === "override"
                  ? "btn-primary justify-center"
                  : "inline-flex items-center justify-center rounded-md bg-red-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600 disabled:opacity-50"
              }
              onClick={confirmDialog}
              disabled={Boolean(busyId)}
            >
              {busyId && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              {dialog?.kind === "override" ? "Approve with override" : "Reject submission"}
            </button>
          </>
        }
      >
        <label className="block">
          <span className="mb-1 block text-sm font-medium text-gray-700">
            {dialog?.kind === "override"
              ? "Override reason (stored in the audit log)"
              : "Rejection reason (stored in the audit log)"}
          </span>
          <textarea
            className="input min-h-[96px] resize-y"
            value={dialogReason}
            onChange={(event) => {
              setDialogReason(event.target.value);
              if (dialogError) setDialogError(null);
            }}
            placeholder={
              dialog?.kind === "override"
                ? "e.g. Student already accepted an earlier verbal offer; dean approved an exception."
                : "e.g. Duplicate of a submission already in the register."
            }
            autoFocus
            aria-invalid={Boolean(dialogError)}
          />
        </label>
        {dialogError && (
          <p className="mt-2 flex items-start gap-1.5 text-xs text-red-600" role="alert">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            {dialogError}
          </p>
        )}
      </Modal>
    </div>
  );
}
