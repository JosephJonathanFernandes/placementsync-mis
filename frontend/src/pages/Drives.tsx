import { useCallback, useEffect, useState } from "react";
import {
  CalendarPlus,
  ChevronDown,
  ChevronUp,
  Loader2,
  Pencil,
  Users,
} from "lucide-react";
import { Modal } from "@/components/Modal";
import { Panel } from "@/components/Panel";
import { driveService } from "@/services/api";
import type { Drive, DriveApplication } from "@/types";

const STAGES = ["applied", "shortlisted", "interviewed", "selected", "rejected"];
const DRIVE_STATUSES = ["scheduled", "ongoing", "completed", "cancelled"];
const JOB_TYPES = ["full_time", "internship", "both"];

const STATUS_STYLES: Record<string, string> = {
  scheduled: "bg-sky-50 text-sky-700 border-sky-200",
  ongoing: "bg-amber-50 text-amber-700 border-amber-200",
  completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  cancelled: "bg-gray-100 text-gray-600 border-gray-200",
};

const DATE_FLAGS = [
  { key: "has_online_test", label: "Online test" },
  { key: "has_group_discussion", label: "Group discussion" },
  { key: "has_technical_interview", label: "Technical interview" },
  { key: "has_hr_interview", label: "HR interview" },
  { key: "has_final_round", label: "Final round" },
] as const;

type DateFlagKey = (typeof DATE_FLAGS)[number]["key"];

interface DriveForm {
  company_name: string;
  job_role: string;
  job_type: string;
  min_cgpa: string;
  eligible_branches: string;
  eligible_academic_years: string;
  package_min: string;
  package_max: string;
  job_location: string;
  drive_date: string;
  registration_start: string;
  registration_end: string;
}

interface EditDriveForm extends DriveForm {
  status: string;
  has_online_test: boolean;
  has_group_discussion: boolean;
  has_technical_interview: boolean;
  has_hr_interview: boolean;
  has_final_round: boolean;
}

const EMPTY_FORM: DriveForm = {
  company_name: "",
  job_role: "",
  job_type: "full_time",
  min_cgpa: "",
  eligible_branches: "",
  eligible_academic_years: "",
  package_min: "",
  package_max: "",
  job_location: "",
  drive_date: "",
  registration_end: "",
  registration_start: "",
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

function localToIso(value: string): string | null {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date.toISOString();
}

function nullable(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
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

function jobTypeLabel(value: string): string {
  if (value === "full_time") return "Full time";
  if (value === "internship") return "Internship";
  if (value === "both") return "Full time / Internship";
  return value;
}

export function Drives() {
  const [drives, setDrives] = useState<Drive[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [openDrive, setOpenDrive] = useState<number | null>(null);
  const [applications, setApplications] = useState<Record<number, DriveApplication[]>>({});
  const [busy, setBusy] = useState(false);
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [advancingId, setAdvancingId] = useState<number | null>(null);
  const [form, setForm] = useState<DriveForm>(EMPTY_FORM);

  const [editing, setEditing] = useState<Drive | null>(null);
  const [editForm, setEditForm] = useState<EditDriveForm>({ ...EMPTY_FORM, status: "scheduled", has_online_test: false, has_group_discussion: false, has_technical_interview: false, has_hr_interview: false, has_final_round: false });
  const [editError, setEditError] = useState<string | null>(null);
  const [savingEdit, setSavingEdit] = useState(false);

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
    setNotice(null);
    try {
      await driveService.create({
        company_name: form.company_name.trim(),
        job_role: nullable(form.job_role),
        min_cgpa: nullable(form.min_cgpa),
        eligible_branches: nullable(form.eligible_branches),
        eligible_academic_years: nullable(form.eligible_academic_years),
        package_min: nullable(form.package_min),
        package_max: nullable(form.package_max),
        job_location: nullable(form.job_location),
        drive_date: localToIso(form.drive_date),
        registration_start: localToIso(form.registration_start),
        registration_end: localToIso(form.registration_end),
        status: "scheduled",
        job_type: form.job_type,
      });
      setForm(EMPTY_FORM);
      setNotice("Drive created.");
      await load();
    } catch (err: any) {
      setError(errorDetail(err, "Could not create the drive."));
    } finally {
      setBusy(false);
    }
  }

  async function changeStatus(drive: Drive, status: string) {
    setUpdatingId(drive.id);
    setError(null);
    setNotice(null);
    try {
      const response = await driveService.update(drive.id, { status });
      setDrives((prev) =>
        prev.map((row) => (row.id === drive.id ? response.data : row)),
      );
      setNotice(`${drive.company_name} marked ${status}.`);
    } catch (err: any) {
      setError(errorDetail(err, "Could not update the drive status."));
    } finally {
      setUpdatingId(null);
    }
  }

  const openEdit = (drive: Drive) => {
    setEditing(drive);
    setEditForm({
      company_name: drive.company_name,
      job_role: drive.job_role ?? "",
      job_type: drive.job_type ?? "full_time",
      min_cgpa: drive.min_cgpa ?? "",
      eligible_branches: drive.eligible_branches ?? "",
      eligible_academic_years: drive.eligible_academic_years ?? "",
      package_min: drive.package_min ?? "",
      package_max: drive.package_max ?? "",
      job_location: drive.job_location ?? "",
      drive_date: toLocalInput(drive.drive_date),
      registration_start: toLocalInput(drive.registration_start),
      registration_end: toLocalInput(drive.registration_end),
      status: drive.status,
      has_online_test: drive.has_online_test,
      has_group_discussion: drive.has_group_discussion,
      has_technical_interview: drive.has_technical_interview,
      has_hr_interview: drive.has_hr_interview,
      has_final_round: drive.has_final_round,
    });
    setEditError(null);
    setNotice(null);
  };

  const closeEdit = () => {
    if (savingEdit) return;
    setEditing(null);
    setEditError(null);
  };

  async function saveEdit(event: React.FormEvent) {
    event.preventDefault();
    if (!editing) return;
    if (!editForm.company_name.trim()) {
      setEditError("Company name cannot be blank.");
      return;
    }
    setSavingEdit(true);
    setEditError(null);
    try {
      const payload: Record<string, unknown> = {
        company_name: editForm.company_name.trim(),
        job_role: nullable(editForm.job_role),
        job_type: editForm.job_type,
        status: editForm.status,
        min_cgpa: nullable(editForm.min_cgpa),
        eligible_branches: nullable(editForm.eligible_branches),
        eligible_academic_years: nullable(editForm.eligible_academic_years),
        package_min: nullable(editForm.package_min),
        package_max: nullable(editForm.package_max),
        job_location: nullable(editForm.job_location),
        drive_date: localToIso(editForm.drive_date),
        registration_start: localToIso(editForm.registration_start),
        registration_end: localToIso(editForm.registration_end),
      };
      DATE_FLAGS.forEach((flag) => {
        payload[flag.key] = editForm[flag.key as DateFlagKey];
      });
      const response = await driveService.update(editing.id, payload);
      const updated = response.data;
      setDrives((prev) =>
        prev.map((row) => (row.id === updated.id ? updated : row)),
      );
      setEditing(null);
      setNotice("Drive updated.");
    } catch (err: any) {
      setEditError(errorDetail(err, "Could not update the drive."));
    } finally {
      setSavingEdit(false);
    }
  }

  async function toggle(driveId: number) {
    if (openDrive === driveId) {
      setOpenDrive(null);
      return;
    }
    setOpenDrive(driveId);
    if (!applications[driveId]) {
      try {
        const response = await driveService.applications(driveId);
        setApplications((current) => ({ ...current, [driveId]: response.data }));
      } catch (err: any) {
        setError(errorDetail(err, "Could not load drive applications."));
      }
    }
  }

  async function advance(driveId: number, applicationId: number, status: string) {
    setAdvancingId(applicationId);
    setError(null);
    try {
      await driveService.advance(driveId, applicationId, status);
      const response = await driveService.applications(driveId);
      setApplications((current) => ({ ...current, [driveId]: response.data }));
    } catch (err: any) {
      setError(errorDetail(err, "Could not update the application stage."));
    } finally {
      setAdvancingId(null);
    }
  }

  return (
    <div className="page">
      <div className="mb-6">
        <h1 className="text-2xl font-bold">Placement drives</h1>
        <p className="text-sm text-gray-500">
          Create drives with eligibility rules, manage their lifecycle, then move
          candidates through the pipeline.
        </p>
      </div>

      {error && (
        <p className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="mb-4 rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-800" role="status">
          {notice}
        </p>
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
          <Field label="Job type">
            <select
              className="input"
              value={form.job_type}
              onChange={(event) => setForm({ ...form, job_type: event.target.value })}
            >
              {JOB_TYPES.map((type) => (
                <option key={type} value={type}>
                  {jobTypeLabel(type)}
                </option>
              ))}
            </select>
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
          <Field label="Eligible academic years">
            <input
              className="input"
              placeholder="2024-25"
              value={form.eligible_academic_years}
              onChange={(event) =>
                setForm({ ...form, eligible_academic_years: event.target.value })
              }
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
              onChange={(event) =>
                setForm({ ...form, registration_end: event.target.value })
              }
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
            <Loader2 className="h-4 w-4 animate-spin" /> Loading drives...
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
                      {drive.package_max ? ` · up to ${drive.package_max} LPA` : ""}
                      {drive.job_location ? ` · ${drive.job_location}` : ""}
                      {` · ${jobTypeLabel(drive.job_type)}`}
                    </p>
                    <p className="mt-1 text-xs text-gray-500">
                      {drive.min_cgpa ? `CGPA >= ${drive.min_cgpa}` : "Open to all CGPA"}
                      {drive.eligible_branches ? ` · ${drive.eligible_branches}` : ""}
                      {drive.eligible_academic_years
                        ? ` · ${drive.eligible_academic_years}`
                        : ""}
                      {drive.drive_date
                        ? ` · drive ${new Date(drive.drive_date).toLocaleDateString()}`
                        : ""}
                    </p>
                    <p className="mt-1 text-xs text-gray-500">
                      {drive.registration_end
                        ? `Registration closes ${new Date(
                            drive.registration_end,
                          ).toLocaleString()}`
                        : "Registration has no closing date"}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <label className="flex items-center gap-1.5 text-xs text-gray-500">
                      <span className="sr-only">Drive status</span>
                      <select
                        aria-label={`Status for ${drive.company_name}`}
                        className={`rounded-full border px-2.5 py-1 text-xs font-semibold capitalize focus:outline-none focus:ring-2 focus:ring-indigo-500 ${
                          STATUS_STYLES[drive.status] ??
                          "border-gray-200 bg-gray-100 text-gray-700"
                        }`}
                        value={drive.status}
                        disabled={updatingId === drive.id}
                        onChange={(event) => void changeStatus(drive, event.target.value)}
                      >
                        {DRIVE_STATUSES.map((status) => (
                          <option key={status} value={status}>
                            {status}
                          </option>
                        ))}
                      </select>
                    </label>
                    <button
                      type="button"
                      className="btn-outline px-3 py-1 text-xs"
                      onClick={() => openEdit(drive)}
                    >
                      <Pencil className="mr-1 h-3 w-3" /> Edit
                    </button>
                    <button
                      type="button"
                      className="btn-outline px-3 py-1 text-xs"
                      onClick={() => toggle(drive.id)}
                    >
                      <Users className="mr-1 h-3 w-3" />
                      {isOpen ? (
                        <ChevronUp className="h-3 w-3" />
                      ) : (
                        <ChevronDown className="h-3 w-3" />
                      )}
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
                              <td className="font-medium">
                                {application.student_name ?? "—"}
                              </td>
                              <td>{application.roll_number ?? "—"}</td>
                              <td>{application.branch ?? "—"}</td>
                              <td>{application.cgpa ?? "—"}</td>
                              <td>
                                <select
                                  className="input py-1"
                                  value={application.status}
                                  disabled={advancingId === application.id}
                                  onChange={(event) =>
                                    void advance(
                                      drive.id,
                                      application.id,
                                      event.target.value,
                                    )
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

      <Modal
        open={editing !== null}
        onClose={closeEdit}
        title="Edit placement drive"
        description={
          editing
            ? `Update details and lifecycle for the ${editing.company_name} drive. Changes are recorded in the audit log.`
            : null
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
              form="drive-edit-form"
              className="btn-primary justify-center"
              disabled={savingEdit}
            >
              {savingEdit && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              Save changes
            </button>
          </>
        }
      >
        <form id="drive-edit-form" onSubmit={saveEdit} className="grid gap-3 sm:grid-cols-2">
          <Field label="Company">
            <input
              className="input"
              required
              value={editForm.company_name}
              onChange={(event) =>
                setEditForm({ ...editForm, company_name: event.target.value })
              }
            />
          </Field>
          <Field label="Role">
            <input
              className="input"
              value={editForm.job_role}
              onChange={(event) =>
                setEditForm({ ...editForm, job_role: event.target.value })
              }
            />
          </Field>
          <Field label="Status">
            <select
              className="input"
              value={editForm.status}
              onChange={(event) =>
                setEditForm({ ...editForm, status: event.target.value })
              }
            >
              {DRIVE_STATUSES.map((status) => (
                <option key={status} value={status}>
                  {status}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Job type">
            <select
              className="input"
              value={editForm.job_type}
              onChange={(event) =>
                setEditForm({ ...editForm, job_type: event.target.value })
              }
            >
              {JOB_TYPES.map((type) => (
                <option key={type} value={type}>
                  {jobTypeLabel(type)}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Minimum CGPA">
            <input
              className="input"
              value={editForm.min_cgpa}
              onChange={(event) =>
                setEditForm({ ...editForm, min_cgpa: event.target.value })
              }
            />
          </Field>
          <Field label="Package (LPA)">
            <input
              className="input"
              value={editForm.package_max}
              onChange={(event) =>
                setEditForm({ ...editForm, package_max: event.target.value })
              }
            />
          </Field>
          <Field label="Eligible branches">
            <input
              className="input"
              value={editForm.eligible_branches}
              onChange={(event) =>
                setEditForm({ ...editForm, eligible_branches: event.target.value })
              }
            />
          </Field>
          <Field label="Eligible academic years">
            <input
              className="input"
              value={editForm.eligible_academic_years}
              onChange={(event) =>
                setEditForm({
                  ...editForm,
                  eligible_academic_years: event.target.value,
                })
              }
            />
          </Field>
          <Field label="Location">
            <input
              className="input"
              value={editForm.job_location}
              onChange={(event) =>
                setEditForm({ ...editForm, job_location: event.target.value })
              }
            />
          </Field>
          <Field label="Drive date">
            <input
              className="input"
              type="datetime-local"
              value={editForm.drive_date}
              onChange={(event) =>
                setEditForm({ ...editForm, drive_date: event.target.value })
              }
            />
          </Field>
          <Field label="Registration opens">
            <input
              className="input"
              type="datetime-local"
              value={editForm.registration_start}
              onChange={(event) =>
                setEditForm({
                  ...editForm,
                  registration_start: event.target.value,
                })
              }
            />
          </Field>
          <Field label="Registration closes">
            <input
              className="input"
              type="datetime-local"
              value={editForm.registration_end}
              onChange={(event) =>
                setEditForm({ ...editForm, registration_end: event.target.value })
              }
            />
          </Field>
          <div className="sm:col-span-2">
            <span className="mb-1 block text-sm font-medium text-gray-700">
              Rounds
            </span>
            <div className="flex flex-wrap gap-x-4 gap-y-2">
              {DATE_FLAGS.map((flag) => (
                <label
                  key={flag.key}
                  className="flex items-center gap-1.5 text-sm text-gray-700"
                >
                  <input
                    type="checkbox"
                    className="h-4 w-4 rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
                    checked={editForm[flag.key as DateFlagKey]}
                    onChange={(event) =>
                      setEditForm({
                        ...editForm,
                        [flag.key]: event.target.checked,
                      } as EditDriveForm)
                    }
                  />
                  {flag.label}
                </label>
              ))}
            </div>
          </div>
          {editError && (
            <p
              className="sm:col-span-2 text-xs text-red-600"
              role="alert"
            >
              {editError}
            </p>
          )}
        </form>
      </Modal>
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
