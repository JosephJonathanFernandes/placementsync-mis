import { useCallback, useEffect, useState } from "react";
import { BadgeCheck, CheckCircle2, Clock3, FileText, Loader2, RefreshCw, ShieldCheck, XCircle } from "lucide-react";
import { verificationService } from "@/services/api";
import type { OfferLetter, StudentProfile, Submission, VerificationSummary } from "@/types";
import { Panel } from "@/components/Panel";

type Tab = "submissions" | "letters" | "students";

interface SubmissionRow extends Submission {
  student_name: string | null;
  roll_number: string | null;
  branch: string | null;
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

  const cards = [
    { label: "Pending submissions", value: summary?.pending_submissions ?? 0, icon: Clock3 },
    { label: "Offer letters to check", value: summary?.pending_offer_letters ?? 0, icon: FileText },
    { label: "Students to verify", value: summary?.unverified_students ?? 0, icon: ShieldCheck },
  ];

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
          <RefreshCw className="mr-2 h-4 w-4" /> Refresh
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
        <p className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
      )}

      <div className="mb-4 flex flex-wrap gap-2">
        {(
          [
            ["submissions", "Student submissions"],
            ["letters", "Offer letters"],
            ["students", "Student accounts"],
          ] as Array<[Tab, string]>
        ).map(([id, label]) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={
              tab === id
                ? "rounded-md bg-indigo-600 px-3 py-2 text-sm font-semibold text-white"
                : "rounded-md border border-gray-300 bg-white px-3 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-50"
            }
          >
            {label}
          </button>
        ))}
      </div>

      {loading ? (
        <Panel>
          <p className="flex items-center gap-2 text-sm text-gray-500">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading…
          </p>
        </Panel>
      ) : (
        <>
          {tab === "submissions" && (
            <Panel className="overflow-x-auto">
              {submissions.length === 0 ? (
                <p className="text-sm text-gray-500">No submissions waiting for approval.</p>
              ) : (
                <table className="table">
                  <thead>
                    <tr>
                      <th>Student</th>
                      <th>Company</th>
                      <th>Role</th>
                      <th>Package</th>
                      <th>Submitted</th>
                      <th className="text-right">Decision</th>
                    </tr>
                  </thead>
                  <tbody>
                    {submissions.map((row) => (
                      <tr key={row.id}>
                        <td>
                          <p className="font-medium">{row.student_name ?? "—"}</p>
                          <p className="text-xs text-gray-500">
                            {row.roll_number ?? "no roll"} {row.branch ? `· ${row.branch}` : ""}
                          </p>
                        </td>
                        <td>{row.company_name}</td>
                        <td>{row.job_role ?? "—"}</td>
                        <td>{row.package ?? "—"}</td>
                        <td className="text-xs text-gray-500">
                          {new Date(row.created_at).toLocaleDateString()}
                        </td>
                        <td className="text-right">
                          <div className="flex justify-end gap-2">
                            <button
                              className="btn-primary px-3 py-1 text-xs"
                              disabled={busyId === `s-${row.id}`}
                              onClick={() =>
                                run(`s-${row.id}`, () =>
                                  verificationService.approveSubmission(row.id),
                                )
                              }
                            >
                              <CheckCircle2 className="mr-1 h-3 w-3" /> Approve
                            </button>
                            <button
                              className="btn-outline px-3 py-1 text-xs"
                              disabled={busyId === `s-${row.id}`}
                              onClick={() =>
                                run(`s-${row.id}`, () =>
                                  verificationService.rejectSubmission(
                                    row.id,
                                    "Rejected by placement office",
                                  ),
                                )
                              }
                            >
                              <XCircle className="mr-1 h-3 w-3" /> Reject
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </Panel>
          )}

          {tab === "letters" && (
            <Panel className="overflow-x-auto">
              {letters.length === 0 ? (
                <p className="text-sm text-gray-500">No offer letters uploaded.</p>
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
                <p className="text-sm text-gray-500">No student accounts registered yet.</p>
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
                            className={student.is_verified ? "btn-outline px-3 py-1 text-xs" : "btn-primary px-3 py-1 text-xs"}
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
    </div>
  );
}
