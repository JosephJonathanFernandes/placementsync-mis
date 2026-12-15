import { useCallback, useEffect, useState } from "react";
import { CalendarPlus, ChevronDown, ChevronUp, Loader2, Users } from "lucide-react";
import { driveService } from "@/services/api";
import type { Drive, DriveApplication } from "@/types";
import { Panel } from "@/components/Panel";

const STAGES = ["applied", "shortlisted", "interviewed", "selected", "rejected"];

export function Drives() {
  const [drives, setDrives] = useState<Drive[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [openDrive, setOpenDrive] = useState<number | null>(null);
  const [applications, setApplications] = useState<Record<number, DriveApplication[]>>({});
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({
    company_name: "",
    job_role: "",
    min_cgpa: "",
    eligible_branches: "",
    package_max: "",
    job_location: "",
    drive_date: "",
    registration_end: "",
  });

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await driveService.list();
      setDrives(response.data);
    } catch {
      setError("Could not load drives.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await driveService.create({
        company_name: form.company_name,
        job_role: form.job_role || null,
        min_cgpa: form.min_cgpa || null,
        eligible_branches: form.eligible_branches || null,
        package_max: form.package_max || null,
        job_location: form.job_location || null,
        drive_date: form.drive_date ? `${form.drive_date}:00` : null,
        registration_end: form.registration_end ? `${form.registration_end}:00` : null,
        status: "scheduled",
        job_type: "full_time",
      });
      setForm({
        company_name: "",
        job_role: "",
        min_cgpa: "",
        eligible_branches: "",
        package_max: "",
        job_location: "",
        drive_date: "",
        registration_end: "",
      });
      await load();
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setError(typeof detail === "string" ? detail : "Could not create the drive.");
    } finally {
      setBusy(false);
    }
  }

  async function toggle(driveId: number) {
    if (openDrive === driveId) {
      setOpenDrive(null);
      return;
    }
    setOpenDrive(driveId);
    if (!applications[driveId]) {
      const response = await driveService.applications(driveId);
      setApplications((current) => ({ ...current, [driveId]: response.data }));
    }
  }

  async function advance(driveId: number, applicationId: number, status: string) {
    await driveService.advance(driveId, applicationId, status);
    const response = await driveService.applications(driveId);
    setApplications((current) => ({ ...current, [driveId]: response.data }));
  }

  return (
    <div className="page">
      <div className="mb-6">
        <h1 className="text-2xl font-bold">Placement drives</h1>
        <p className="text-sm text-gray-500">
          Create drives with eligibility rules, then move candidates through the pipeline.
        </p>
      </div>

      {error && (
        <p className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
      )}

      <Panel className="mb-6">
        <h2 className="mb-4 flex items-center gap-2 font-semibold">
          <CalendarPlus className="h-4 w-4 text-indigo-600" /> New drive
        </h2>
        <form onSubmit={create} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Company">
            <input
              className="input"
              required
              value={form.company_name}
              onChange={(event) => setForm({ ...form, company_name: event.target.value })}
            />
          </Field>
          <Field label="Role">
            <input
              className="input"
              value={form.job_role}
              onChange={(event) => setForm({ ...form, job_role: event.target.value })}
            />
          </Field>
          <Field label="Minimum CGPA">
            <input
              className="input"
              value={form.min_cgpa}
              onChange={(event) => setForm({ ...form, min_cgpa: event.target.value })}
            />
          </Field>
          <Field label="Eligible branches (comma separated)">
            <input
              className="input"
              placeholder="CSE,ISE,ECE"
              value={form.eligible_branches}
              onChange={(event) => setForm({ ...form, eligible_branches: event.target.value })}
            />
          </Field>
          <Field label="Package (LPA)">
            <input
              className="input"
              value={form.package_max}
              onChange={(event) => setForm({ ...form, package_max: event.target.value })}
            />
          </Field>
          <Field label="Location">
            <input
              className="input"
              value={form.job_location}
              onChange={(event) => setForm({ ...form, job_location: event.target.value })}
            />
          </Field>
          <Field label="Drive date">
            <input
              className="input"
              type="datetime-local"
              value={form.drive_date}
              onChange={(event) => setForm({ ...form, drive_date: event.target.value })}
            />
          </Field>
          <Field label="Registration closes">
            <input
              className="input"
              type="datetime-local"
              value={form.registration_end}
              onChange={(event) => setForm({ ...form, registration_end: event.target.value })}
            />
          </Field>
          <div className="sm:col-span-2 lg:col-span-4">
            <button className="btn-primary" disabled={busy}>
              {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              Create drive
            </button>
          </div>
        </form>
      </Panel>

      {loading ? (
        <Panel>
          <p className="flex items-center gap-2 text-sm text-gray-500">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading drives…
          </p>
        </Panel>
      ) : drives.length === 0 ? (
        <Panel>
          <p className="text-sm text-gray-500">No drives scheduled yet.</p>
        </Panel>
      ) : (
        <div className="space-y-3">
          {drives.map((drive) => {
            const isOpen = openDrive === drive.id;
            const rows = applications[drive.id] ?? [];
            return (
              <Panel key={drive.id}>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="text-lg font-semibold">{drive.company_name}</p>
                    <p className="text-sm text-gray-500">
                      {drive.job_role ?? "Role TBA"}
                      {drive.package_max ? ` · ${drive.package_max} LPA` : ""}
                      {drive.job_location ? ` · ${drive.job_location}` : ""}
                    </p>
                    <p className="mt-1 text-xs text-gray-500">
                      {drive.min_cgpa ? `CGPA ≥ ${drive.min_cgpa}` : "Open to all CGPA"}
                      {drive.eligible_branches ? ` · ${drive.eligible_branches}` : ""}
                      {drive.drive_date
                        ? ` · drive ${new Date(drive.drive_date).toLocaleDateString()}`
                        : ""}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="rounded-full bg-gray-100 px-3 py-1 text-xs font-semibold capitalize text-gray-700">
                      {drive.status}
                    </span>
                    <button className="btn-outline px-3 py-1 text-xs" onClick={() => toggle(drive.id)}>
                      <Users className="mr-1 h-3 w-3" />
                      {isOpen ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                      Applications
                    </button>
                  </div>
                </div>

                {isOpen && (
                  <div className="mt-4 border-t border-gray-100 pt-4">
                    {rows.length === 0 ? (
                      <p className="text-sm text-gray-500">No applications yet.</p>
                    ) : (
                      <table className="table">
                        <thead>
                          <tr>
                            <th>Student</th>
                            <th>Roll</th>
                            <th>Branch</th>
                            <th>CGPA</th>
                            <th>Stage</th>
                          </tr>
                        </thead>
                        <tbody>
                          {rows.map((application) => (
                            <tr key={application.id}>
                              <td className="font-medium">{application.student_name ?? "—"}</td>
                              <td>{application.roll_number ?? "—"}</td>
                              <td>{application.branch ?? "—"}</td>
                              <td>{application.cgpa ?? "—"}</td>
                              <td>
                                <select
                                  className="input py-1"
                                  value={application.status}
                                  onChange={(event) =>
                                    advance(drive.id, application.id, event.target.value)
                                  }
                                >
                                  {STAGES.map((stage) => (
                                    <option key={stage} value={stage}>
                                      {stage}
                                    </option>
                                  ))}
                                </select>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )}
                  </div>
                )}
              </Panel>
            );
          })}
        </div>
      )}
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium text-gray-700">{label}</span>
      {children}
    </label>
  );
}
