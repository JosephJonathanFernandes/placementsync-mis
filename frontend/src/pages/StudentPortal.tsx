import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  BadgeCheck,
  Bell,
  Building2,
  CheckCircle2,
  Circle,
  Clock3,
  FileUp,
  GraduationCap,
  Loader2,
  LogOut,
  Send,
  Trash2,
  XCircle,
} from "lucide-react";
import { OfferStatusBadge } from "@/components/OfferStatusBadge";
import {
  driveService,
  getStudentToken,
  removeStudentSession,
  studentNotificationService,
  studentService,
} from "@/services/api";
import type {
  Drive,
  DriveApplication,
  NotificationItem,
  OfferLetter,
  StudentDashboard,
  StudentPolicyCheck,
  StudentProfile,
  Submission,
  TrackedApplication,
} from "@/types";

type Tab =
  | "overview"
  | "submit"
  | "applications"
  | "drives"
  | "letters"
  | "notifications";

const TABS: Array<{ id: Tab; label: string }> = [
  { id: "overview", label: "Overview" },
  { id: "submit", label: "Submit placement" },
  { id: "applications", label: "My applications" },
  { id: "drives", label: "Drives" },
  { id: "letters", label: "Offer letters" },
  { id: "notifications", label: "Notifications" },
];

export function StudentPortal() {
  const navigate = useNavigate();
  const [tab, setTab] = useState<Tab>("overview");
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [dashboard, setDashboard] = useState<StudentDashboard | null>(null);
  const [submissions, setSubmissions] = useState<Submission[]>([]);
  const [official, setOfficial] = useState<Submission[]>([]);
  const [tracked, setTracked] = useState<TrackedApplication[]>([]);
  const [drives, setDrives] = useState<Drive[]>([]);
  const [myApplications, setMyApplications] = useState<DriveApplication[]>([]);
  const [letters, setLetters] = useState<OfferLetter[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadNotifications, setUnreadNotifications] = useState(0);
  const [notificationFilter, setNotificationFilter] = useState<{
    unreadOnly?: boolean;
    category?: string;
  }>({});
  const [notificationLimit, setNotificationLimit] = useState(50);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refreshNotifications = useCallback(async () => {
    try {
      const [listRes, countRes] = await Promise.all([
        studentNotificationService.list({
          limit: notificationLimit,
          unread_only: notificationFilter.unreadOnly || undefined,
          category: notificationFilter.category || undefined,
        }),
        studentNotificationService.unreadCount(),
      ]);
      setNotifications(listRes.data);
      setUnreadNotifications(countRes.data.unread);
    } catch {
      // A later poll or the next full refresh will retry.
    }
  }, [notificationFilter, notificationLimit]);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [
        profileRes,
        dashboardRes,
        submissionsRes,
        officialRes,
        trackedRes,
        drivesRes,
        appsRes,
        lettersRes,
      ] = await Promise.all([
        studentService.profile(),
        studentService.dashboard(),
        studentService.submissions(),
        studentService.officialRecords(),
        studentService.tracked(),
        driveService.studentOpen(),
        driveService.myApplications(),
        studentService.offerLetters(),
      ]);
      setProfile(profileRes.data);
      setDashboard(dashboardRes.data);
      setSubmissions(submissionsRes.data);
      setOfficial(officialRes.data);
      setTracked(trackedRes.data);
      setDrives(drivesRes.data);
      setMyApplications(appsRes.data);
      setLetters(lettersRes.data);
    } catch (err: any) {
      if (err?.response?.status !== 401) {
        setError("Could not load your portal. Try refreshing the page.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!getStudentToken()) {
      navigate("/student/login", { replace: true });
      return;
    }
    refresh();
  }, [navigate, refresh]);

  // Students have no WebSocket; poll their durable inbox while the portal is
  // open so deadline reminders and verification outcomes show up promptly.
  // Refetches whenever the inbox filter or page size changes.
  useEffect(() => {
    if (!getStudentToken()) return;
    void refreshNotifications();
    const timer = window.setInterval(() => {
      void refreshNotifications();
    }, 60_000);
    return () => window.clearInterval(timer);
  }, [refreshNotifications]);

  const changeNotificationFilter = (next: {
    unreadOnly?: boolean;
    category?: string;
  }) => {
    setNotificationLimit(50);
    setNotificationFilter(next);
  };

  const markNotificationRead = async (id: number) => {
    const target = notifications.find((item) => item.id === id);
    if (!target || target.is_read) return;
    try {
      const { data } = await studentNotificationService.markRead(id);
      setNotifications((prev) =>
        notificationFilter.unreadOnly
          ? prev.filter((item) => item.id !== id)
          : prev.map((item) => (item.id === id ? data : item)),
      );
      setUnreadNotifications((prev) => Math.max(0, prev - 1));
    } catch {
      void refreshNotifications();
    }
  };

  const markNotificationUnread = async (id: number) => {
    const target = notifications.find((item) => item.id === id);
    if (!target || !target.is_read) return;
    try {
      const { data } = await studentNotificationService.markUnread(id);
      setNotifications((prev) =>
        prev.map((item) => (item.id === id ? data : item)),
      );
      setUnreadNotifications((prev) => prev + 1);
    } catch {
      void refreshNotifications();
    }
  };

  const markAllNotificationsRead = async () => {
    try {
      await studentNotificationService.markAllRead();
      setNotifications((prev) =>
        notificationFilter.unreadOnly
          ? []
          : prev.map((item) => ({
              ...item,
              is_read: true,
              read_at: item.read_at ?? new Date().toISOString(),
            })),
      );
      setUnreadNotifications(0);
    } catch {
      void refreshNotifications();
    }
  };

  const clearReadNotifications = async () => {
    try {
      const { data } = await studentNotificationService.clearRead();
      setNotifications((prev) => prev.filter((item) => !item.is_read));
      setUnreadNotifications(data.unread);
    } catch {
      void refreshNotifications();
    }
  };

  const logout = () => {
    removeStudentSession();
    navigate("/student/login", { replace: true });
  };

  if (loading && !profile) {
    return (
      <Shell>
        <div className="flex items-center gap-3 text-gray-500">
          <Loader2 className="h-5 w-5 animate-spin" /> Loading your portal…
        </div>
      </Shell>
    );
  }

  return (
    <Shell>
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-indigo-600">
            Student portal
          </p>
          <h1 className="text-2xl font-bold">{profile?.name ?? "Student"}</h1>
          <p className="text-sm text-gray-500">
            {profile?.roll_number} {profile?.branch ? `· ${profile.branch}` : ""}{" "}
            {profile?.academic_year ? `· ${profile.academic_year}` : ""}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setTab("notifications")}
            className="btn-outline relative"
            aria-label={
              unreadNotifications > 0
                ? `Notifications, ${unreadNotifications} unread`
                : "Notifications"
            }
          >
            <Bell className="h-4 w-4 sm:mr-2" />
            <span className="hidden sm:inline">Notifications</span>
            {unreadNotifications > 0 && (
              <span className="absolute -right-1.5 -top-1.5 flex h-4 min-w-[1rem] items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white">
                {unreadNotifications > 9 ? "9+" : unreadNotifications}
              </span>
            )}
          </button>
          <button onClick={logout} className="btn-outline">
            <LogOut className="mr-2 h-4 w-4" /> Sign out
          </button>
        </div>
      </header>

      {profile && !profile.is_verified && (
        <Banner tone="amber" icon={<Clock3 className="h-4 w-4" />}>
          Your account is awaiting verification by the placement office. You can browse drives,
          but submissions are unlocked once your roll number is verified.
        </Banner>
      )}
      {error && (
        <Banner tone="red" icon={<AlertCircle className="h-4 w-4" />}>
          {error}
        </Banner>
      )}

      <nav className="mb-6 flex flex-wrap gap-2">
        {TABS.map((item) => (
          <button
            key={item.id}
            onClick={() => setTab(item.id)}
            className={
              tab === item.id
                ? "rounded-md bg-indigo-600 px-3 py-2 text-sm font-semibold text-white"
                : "rounded-md border border-gray-300 bg-white px-3 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-50"
            }
          >
            {item.label}
            {item.id === "notifications" && unreadNotifications > 0 && (
              <span
                className={`ml-1.5 inline-flex h-4 min-w-[1rem] items-center justify-center rounded-full px-1 text-[10px] font-bold ${
                  tab === item.id
                    ? "bg-white text-indigo-700"
                    : "bg-red-500 text-white"
                }`}
              >
                {unreadNotifications > 9 ? "9+" : unreadNotifications}
              </span>
            )}
          </button>
        ))}
      </nav>

      {tab === "overview" && dashboard && (
        <Overview
          dashboard={dashboard}
          official={official}
          submissions={submissions}
          onChanged={refresh}
        />
      )}
      {tab === "submit" && (
        <SubmitForm verified={Boolean(profile?.is_verified)} onDone={refresh} />
      )}
      {tab === "applications" && (
        <Applications tracked={tracked} onChange={refresh} />
      )}
      {tab === "drives" && (
        <Drives
          drives={drives}
          myApplications={myApplications}
          onApplied={refresh}
        />
      )}
      {tab === "letters" && <OfferLetters letters={letters} onChange={refresh} />}
      {tab === "notifications" && (
        <NotificationsPanel
          notifications={notifications}
          unreadCount={unreadNotifications}
          filter={notificationFilter}
          onFilterChange={changeNotificationFilter}
          onMarkRead={(id) => void markNotificationRead(id)}
          onMarkUnread={(id) => void markNotificationUnread(id)}
          onMarkAllRead={() => void markAllNotificationsRead()}
          onClearRead={() => void clearReadNotifications()}
          hasMore={notifications.length >= notificationLimit}
          onLoadMore={() => setNotificationLimit((prev) => prev + 50)}
        />
      )}
    </Shell>
  );
}

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-gray-50">
      <div className="border-b border-gray-200 bg-white px-4 py-3">
        <div className="mx-auto flex max-w-5xl items-center gap-3">
          <div className="rounded-md bg-indigo-600 p-1.5 text-white">
            <GraduationCap className="h-5 w-5" />
          </div>
          <span className="font-bold tracking-tight">PlacementSync</span>
        </div>
      </div>
      <main className="mx-auto max-w-5xl px-4 py-8">{children}</main>
    </div>
  );
}

function Banner({
  tone,
  icon,
  children,
}: {
  tone: "amber" | "red" | "emerald";
  icon: React.ReactNode;
  children: React.ReactNode;
}) {
  const tones = {
    amber: "bg-amber-50 text-amber-800 border-amber-200",
    red: "bg-red-50 text-red-700 border-red-200",
    emerald: "bg-emerald-50 text-emerald-800 border-emerald-200",
  } as const;
  return (
    <div className={`mb-5 flex items-start gap-2 rounded-lg border px-4 py-3 text-sm ${tones[tone]}`}>
      <span className="mt-0.5">{icon}</span>
      <span>{children}</span>
    </div>
  );
}

function Overview({
  dashboard,
  official,
  submissions,
  onChanged,
}: {
  dashboard: StudentDashboard;
  official: Submission[];
  submissions: Submission[];
  onChanged: () => void;
}) {
  const cards = [
    { label: "Official placements", value: dashboard.stats.official_placements },
    { label: "Awaiting verification", value: dashboard.stats.submissions_pending },
    { label: "Applications tracked", value: dashboard.stats.applications_tracked },
    { label: "Offer letters verified", value: dashboard.stats.offer_letters_verified },
  ];

  return (
    <div className="space-y-6">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((card) => (
          <div key={card.label} className="panel p-4">
            <p className="text-xs uppercase tracking-wide text-gray-500">{card.label}</p>
            <p className="mt-1 text-2xl font-bold">{card.value}</p>
          </div>
        ))}
      </div>

      {dashboard.register_linked ? (
        <Banner tone="emerald" icon={<BadgeCheck className="h-4 w-4" />}>
          Your roll number is matched to the official placement register.
        </Banner>
      ) : (
        <Banner tone="amber" icon={<AlertCircle className="h-4 w-4" />}>
          We could not find your roll number in the placement register yet. The office links it when
          your first submission is verified.
        </Banner>
      )}

      <section className="panel p-5">
        <h2 className="mb-1 font-semibold">Confirmed by the placement office</h2>
        <p className="mb-3 text-xs text-gray-500">
          Accept or decline each offer here. Your decision is shared with the placement office and
          recorded in the audit log.
        </p>
        <ConfirmedOffers official={official} onChanged={onChanged} />
      </section>

      <section className="panel p-5">
        <h2 className="mb-3 font-semibold">Submission history</h2>
        {submissions.length === 0 ? (
          <p className="text-sm text-gray-500">You have not submitted a placement yet.</p>
        ) : (
          <ul className="divide-y divide-gray-100">
            {submissions.map((record) => (
              <li key={record.id} className="flex items-center justify-between py-3">
                <div>
                  <p className="font-medium">{record.company_name}</p>
                  <p className="text-xs text-gray-500">
                    {record.job_role ?? "Role not set"} · submitted{" "}
                    {new Date(record.created_at).toLocaleDateString()}
                  </p>
                </div>
                <StatusPill status={record.approval_status} />
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function ConfirmedOffers({
  official,
  onChanged,
}: {
  official: Submission[];
  onChanged: () => void;
}) {
  const [pendingId, setPendingId] = useState<number | null>(null);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  const respond = async (record: Submission, decision: "accepted" | "declined") => {
    setPendingId(record.id);
    setMessage(null);
    try {
      await studentService.respondToOffer(record.id, { offer_status: decision });
      setMessage({
        kind: "ok",
        text:
          decision === "accepted"
            ? `You accepted the ${record.company_name} offer.`
            : `You declined the ${record.company_name} offer.`,
      });
      onChanged();
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setMessage({
        kind: "error",
        text:
          typeof detail === "string"
            ? detail
            : "Could not record your response. Please try again.",
      });
    } finally {
      setPendingId(null);
    }
  };

  if (official.length === 0) {
    return (
      <p className="text-sm text-gray-500">
        No confirmed placements yet. When the office approves a submission it appears here.
      </p>
    );
  }

  return (
    <div className="space-y-3">
      {message && (
        <div
          className={`rounded-md px-3 py-2 text-sm ${
            message.kind === "ok"
              ? "bg-emerald-50 text-emerald-700"
              : "bg-red-50 text-red-700"
          }`}
        >
          {message.text}
        </div>
      )}

      <div className="overflow-x-auto">
        <table className="table">
          <thead>
            <tr>
              <th>Company</th>
              <th>Role</th>
              <th>Package</th>
              <th>Offer status</th>
              <th>Deadline</th>
              <th>Joining</th>
              <th>Your response</th>
            </tr>
          </thead>
          <tbody>
            {official.map((record) => {
              const busy = pendingId === record.id;
              const finalised =
                record.offer_status === "joined" || record.offer_status === "revoked";
              return (
                <tr key={record.id}>
                  <td className="font-medium">{record.company_name}</td>
                  <td>{record.job_role ?? "—"}</td>
                  <td>{record.package ?? "—"}</td>
                  <td>
                    <OfferStatusBadge status={record.offer_status} />
                    {record.offer_status_note && (
                      <p className="mt-1 max-w-[16rem] text-[11px] text-gray-500">
                        {record.offer_status_note}
                      </p>
                    )}
                  </td>
                  <td className="text-sm">
                    {record.offer_deadline
                      ? new Date(record.offer_deadline).toLocaleDateString()
                      : "—"}
                  </td>
                  <td className="text-sm">
                    {record.joining_date
                      ? new Date(record.joining_date).toLocaleDateString()
                      : "—"}
                  </td>
                  <td>
                    {finalised ? (
                      <span className="text-xs text-gray-500">Finalised by the office</span>
                    ) : (
                      <div className="flex flex-wrap gap-1.5">
                        <button
                          type="button"
                          className="btn-primary px-2.5 py-1 text-xs"
                          disabled={busy || record.offer_status === "accepted"}
                          onClick={() => respond(record, "accepted")}
                        >
                          {busy ? (
                            <Loader2 className="mr-1 h-3 w-3 animate-spin" />
                          ) : (
                            <CheckCircle2 className="mr-1 h-3 w-3" />
                          )}
                          Accept
                        </button>
                        <button
                          type="button"
                          className="btn-outline px-2.5 py-1 text-xs"
                          disabled={busy || record.offer_status === "declined"}
                          onClick={() => respond(record, "declined")}
                        >
                          <XCircle className="mr-1 h-3 w-3" /> Decline
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function StatusPill({ status }: { status: string }) {
  if (status === "approved") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
        <CheckCircle2 className="h-3 w-3" /> Approved
      </span>
    );
  }
  if (status === "rejected") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2 py-0.5 text-xs font-medium text-red-700">
        <XCircle className="h-3 w-3" /> Rejected
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700">
      <Clock3 className="h-3 w-3" /> Pending
    </span>
  );
}

function SubmitForm({ verified, onDone }: { verified: boolean; onDone: () => void }) {
  const [form, setForm] = useState({
    company_name: "",
    job_role: "",
    package: "",
    selection_date: "",
    status: "Selected",
  });
  const [state, setState] = useState<{ kind: "idle" | "saving" | "ok" | "error"; message?: string }>({
    kind: "idle",
  });
  const [policy, setPolicy] = useState<StudentPolicyCheck | null>(null);
  const [policyLoading, setPolicyLoading] = useState(false);
  const [policyError, setPolicyError] = useState<string | null>(null);

  // Live policy preview: debounce the package field so the student sees
  // whether the submission would pass the one-offer rule before submitting.
  useEffect(() => {
    if (!verified) {
      setPolicy(null);
      setPolicyError(null);
      setPolicyLoading(false);
      return;
    }
    let cancelled = false;
    const packageValue = form.package.trim();
    setPolicyLoading(true);
    setPolicyError(null);
    const timer = window.setTimeout(async () => {
      try {
        const response = await studentService.offerPolicy(packageValue || undefined);
        if (!cancelled) setPolicy(response.data);
      } catch {
        if (!cancelled) {
          setPolicy(null);
          setPolicyError("Could not check the one-offer policy right now.");
        }
      } finally {
        if (!cancelled) setPolicyLoading(false);
      }
    }, 400);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [form.package, verified]);

  const hasPackage = form.package.trim().length > 0;
  const policyBlocked = Boolean(
    policy &&
      !policyLoading &&
      policy.register_linked &&
      policy.policy.one_offer_policy &&
      !policy.allowed &&
      hasPackage,
  );

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setState({ kind: "saving" });
    try {
      await studentService.submit({
        company_name: form.company_name,
        job_role: form.job_role || undefined,
        package: form.package || undefined,
        selection_date: form.selection_date ? `${form.selection_date}T00:00:00` : undefined,
        status: form.status,
      });
      setState({
        kind: "ok",
        message: "Submitted. The placement office will verify it before it reaches the register.",
      });
      setForm({ company_name: "", job_role: "", package: "", selection_date: "", status: "Selected" });
      setPolicy(null);
      onDone();
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setState({
        kind: "error",
        message: typeof detail === "string" ? detail : "Submission failed. Please try again.",
      });
    }
  }

  const policyHint = (() => {
    if (!verified) return null;
    if (policyLoading) {
      return (
        <p className="flex items-center gap-1.5 text-xs text-gray-500">
          <Loader2 className="h-3 w-3 animate-spin" /> Checking the one-offer policy…
        </p>
      );
    }
    if (policyError) {
      return <p className="text-xs text-amber-700">{policyError}</p>;
    }
    if (!policy) return null;
    if (!policy.register_linked) {
      return (
        <p className="text-xs text-amber-700">
          Your roll number is not linked to the placement register yet. The one-offer policy will
          be checked once the placement office links it.
        </p>
      );
    }
    if (!policy.policy.one_offer_policy) {
      return (
        <p className="text-xs text-gray-500">
          No one-offer restriction is active; your submission will only be checked for duplicates
          and by the placement office.
        </p>
      );
    }
    if (!policy.allowed && !hasPackage && policy.active_offer_count > 0) {
      return (
        <p className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
          You already hold an active offer. Enter the new package to see whether it qualifies as a
          dream offer under the one-offer policy.
        </p>
      );
    }
    return (
      <div
        className={`rounded-md border px-3 py-2 text-xs ${
          policy.allowed
            ? "border-emerald-200 bg-emerald-50 text-emerald-800"
            : "border-amber-200 bg-amber-50 text-amber-800"
        }`}
      >
        <p className="flex items-center gap-1.5 font-semibold">
          {policy.allowed ? (
            <CheckCircle2 className="h-3.5 w-3.5" />
          ) : (
            <AlertCircle className="h-3.5 w-3.5" />
          )}
          {policy.allowed
            ? "One-offer policy check: allowed"
            : "One-offer policy check: this submission would be blocked"}
        </p>
        <p className="mt-1 leading-relaxed">{policy.reason}</p>
        {policy.policy.policy_note && (
          <p className="mt-1 italic">Placement office note: {policy.policy.policy_note}</p>
        )}
      </div>
    );
  })();

  return (
    <section className="panel p-6">
      <h2 className="text-lg font-semibold">Submit a placement</h2>
      <p className="mt-1 text-sm text-gray-500">
        Submissions are queued for officer verification. Nothing is added to the official register
        until it is approved.
      </p>

      {!verified && (
        <div className="mt-4">
          <Banner tone="amber" icon={<Clock3 className="h-4 w-4" />}>
            Your account must be verified by the placement office before you can submit.
          </Banner>
        </div>
      )}
      {state.kind === "ok" && (
        <div className="mt-4">
          <Banner tone="emerald" icon={<CheckCircle2 className="h-4 w-4" />}>
            {state.message}
          </Banner>
        </div>
      )}
      {state.kind === "error" && (
        <div className="mt-4">
          <Banner tone="red" icon={<AlertCircle className="h-4 w-4" />}>
            {state.message}
          </Banner>
        </div>
      )}

      <form onSubmit={submit} className="mt-4 grid gap-4 sm:grid-cols-2">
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
        <Field label="Package (LPA)">
          <input
            className="input"
            value={form.package}
            placeholder="e.g. 12 LPA"
            onChange={(event) => setForm({ ...form, package: event.target.value })}
          />
        </Field>
        {policyHint && <div className="sm:col-span-2">{policyHint}</div>}
        <Field label="Selection date">
          <input
            className="input"
            type="date"
            value={form.selection_date}
            onChange={(event) => setForm({ ...form, selection_date: event.target.value })}
          />
        </Field>
        <Field label="Outcome">
          <select
            className="input"
            value={form.status}
            onChange={(event) => setForm({ ...form, status: event.target.value })}
          >
            <option>Selected</option>
            <option>Offered</option>
            <option>Joined</option>
          </select>
        </Field>
        <div className="flex items-end">
          <button
            className="btn-primary w-full justify-center"
            disabled={!verified || state.kind === "saving" || policyBlocked}
            title={
              policyBlocked
                ? "This package does not pass the one-offer policy. Raise the package or contact the placement office."
                : undefined
            }
          >
            {state.kind === "saving" ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <Send className="mr-2 h-4 w-4" />
            )}
            Submit for verification
          </button>
        </div>
      </form>
    </section>
  );
}

function Applications({
  tracked,
  onChange,
}: {
  tracked: TrackedApplication[];
  onChange: () => void;
}) {
  const [form, setForm] = useState({ company_name: "", job_role: "", package: "" });
  const [busy, setBusy] = useState(false);

  async function add(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      await studentService.addTracked({
        company_name: form.company_name,
        job_role: form.job_role || undefined,
        package: form.package || undefined,
        status: "applied",
      });
      setForm({ company_name: "", job_role: "", package: "" });
      onChange();
    } finally {
      setBusy(false);
    }
  }

  async function setStatus(id: number, status: string) {
    await studentService.updateTracked(id, { status });
    onChange();
  }

  async function remove(id: number) {
    await studentService.deleteTracked(id);
    onChange();
  }

  return (
    <div className="space-y-6">
      <section className="panel p-6">
        <h2 className="font-semibold">Track an application</h2>
        <form onSubmit={add} className="mt-4 grid gap-3 sm:grid-cols-4">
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
          <Field label="Package">
            <input
              className="input"
              value={form.package}
              onChange={(event) => setForm({ ...form, package: event.target.value })}
            />
          </Field>
          <div className="flex items-end">
            <button className="btn-primary w-full justify-center" disabled={busy}>
              Add
            </button>
          </div>
        </form>
      </section>

      <section className="panel p-5">
        <h2 className="mb-3 font-semibold">Applications</h2>
        {tracked.length === 0 ? (
          <p className="text-sm text-gray-500">No tracked applications yet.</p>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Company</th>
                <th>Role</th>
                <th>Status</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {tracked.map((entry) => (
                <tr key={entry.id}>
                  <td className="font-medium">{entry.company_name}</td>
                  <td>{entry.job_role ?? "—"}</td>
                  <td>
                    <select
                      className="input py-1"
                      value={entry.status}
                      onChange={(event) => setStatus(entry.id, event.target.value)}
                    >
                      {["applied", "interviewed", "selected", "offered", "joined", "rejected"].map(
                        (status) => (
                          <option key={status} value={status}>
                            {status}
                          </option>
                        ),
                      )}
                    </select>
                  </td>
                  <td className="text-right">
                    <button
                      onClick={() => remove(entry.id)}
                      className="text-xs font-semibold text-red-600 hover:text-red-700"
                    >
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}

function Drives({
  drives,
  myApplications,
  onApplied,
}: {
  drives: Drive[];
  myApplications: DriveApplication[];
  onApplied: () => void;
}) {
  const [message, setMessage] = useState<string | null>(null);
  const [busyDriveId, setBusyDriveId] = useState<number | null>(null);
  const FINAL_STAGES = ["selected", "rejected"];

  async function apply(driveId: number) {
    setMessage(null);
    setBusyDriveId(driveId);
    try {
      await driveService.apply(driveId);
      onApplied();
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setMessage(typeof detail === "string" ? detail : "Could not apply to this drive.");
    } finally {
      setBusyDriveId(null);
    }
  }

  async function withdraw(driveId: number, companyName: string) {
    if (
      !window.confirm(
        `Withdraw your application for ${companyName}? You can re-apply while registration is open.`,
      )
    ) {
      return;
    }
    setMessage(null);
    setBusyDriveId(driveId);
    try {
      await driveService.withdraw(driveId);
      onApplied();
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setMessage(
        typeof detail === "string" ? detail : "Could not withdraw your application.",
      );
    } finally {
      setBusyDriveId(null);
    }
  }

  const statusByDrive = useMemo(() => {
    const map = new Map<number, string>();
    myApplications.forEach((application) => map.set(application.drive_id, application.status));
    return map;
  }, [myApplications]);

  return (
    <div className="space-y-4">
      {message && (
        <Banner tone="amber" icon={<AlertCircle className="h-4 w-4" />}>
          {message}
        </Banner>
      )}
      {drives.length === 0 ? (
        <div className="panel p-6 text-sm text-gray-500">No open drives right now.</div>
      ) : (
        drives.map((drive) => {
          const status = statusByDrive.get(drive.id);
          const registrationClosed = Boolean(
            drive.registration_end && new Date(drive.registration_end).getTime() < Date.now(),
          );
          const canWithdraw = Boolean(
            status && !FINAL_STAGES.includes(status) && !registrationClosed,
          );
          return (
            <div key={drive.id} className="panel p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-lg font-semibold">{drive.company_name}</p>
                  <p className="text-sm text-gray-500">
                    {drive.job_role ?? "Role to be announced"}
                    {drive.package_max ? ` · up to ${drive.package_max} LPA` : ""}
                    {drive.job_location ? ` · ${drive.job_location}` : ""}
                    {drive.job_type ? ` · ${drive.job_type.replace("_", " ")}` : ""}
                  </p>
                  <p className="mt-1 text-xs text-gray-500">
                    {drive.min_cgpa ? `Min CGPA ${drive.min_cgpa}` : "No CGPA cut-off"}
                    {drive.eligible_branches ? ` · ${drive.eligible_branches}` : ""}
                    {drive.registration_end
                      ? ` · apply by ${new Date(drive.registration_end).toLocaleString()}`
                      : ""}
                  </p>
                </div>
                {status ? (
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
                      {status}
                    </span>
                    {canWithdraw && (
                      <button
                        type="button"
                        className="btn-outline px-3 py-1 text-xs"
                        disabled={busyDriveId === drive.id}
                        onClick={() => void withdraw(drive.id, drive.company_name)}
                      >
                        {busyDriveId === drive.id ? (
                          <Loader2 className="mr-1 h-3 w-3 animate-spin" />
                        ) : (
                          <XCircle className="mr-1 h-3 w-3" />
                        )}
                        Withdraw
                      </button>
                    )}
                  </div>
                ) : (
                  <button
                    className="btn-primary"
                    disabled={registrationClosed || busyDriveId === drive.id}
                    onClick={() => void apply(drive.id)}
                  >
                    {busyDriveId === drive.id && (
                      <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                    )}
                    {registrationClosed ? "Registration closed" : "Apply"}
                  </button>
                )}
              </div>
            </div>
          );
        })
      )}
    </div>
  );
}

function OfferLetters({
  letters,
  onChange,
}: {
  letters: OfferLetter[];
  onChange: () => void;
}) {
  const [company, setCompany] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function upload(event: React.FormEvent) {
    event.preventDefault();
    if (!file || !company) return;
    setBusy(true);
    setMessage(null);
    try {
      const response = await studentService.uploadOfferLetter(company, file);
      setMessage(
        `Uploaded. Verification code: ${response.data.verification_code}`,
      );
      setCompany("");
      setFile(null);
      onChange();
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setMessage(typeof detail === "string" ? detail : "Upload failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="panel p-6">
        <h2 className="font-semibold">Upload an offer letter</h2>
        <p className="mt-1 text-sm text-gray-500">
          PDF, PNG or JPEG up to 10 MB. You get a verification code you can share with anyone who
          needs to confirm your offer.
        </p>
        {message && (
          <div className="mt-3">
            <Banner tone="emerald" icon={<CheckCircle2 className="h-4 w-4" />}>
              {message}
            </Banner>
          </div>
        )}
        <form onSubmit={upload} className="mt-4 grid gap-3 sm:grid-cols-3">
          <Field label="Company">
            <input
              className="input"
              required
              value={company}
              onChange={(event) => setCompany(event.target.value)}
            />
          </Field>
          <Field label="File">
            <input
              className="input"
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            />
          </Field>
          <div className="flex items-end">
            <button className="btn-primary w-full justify-center" disabled={busy || !file}>
              {busy ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <FileUp className="mr-2 h-4 w-4" />
              )}
              Upload
            </button>
          </div>
        </form>
      </section>

      <section className="panel p-5">
        <h2 className="mb-3 font-semibold">Your offer letters</h2>
        {letters.length === 0 ? (
          <p className="text-sm text-gray-500">No offer letters uploaded yet.</p>
        ) : (
          <ul className="divide-y divide-gray-100">
            {letters.map((letter) => (
              <li key={letter.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <div>
                  <p className="flex items-center gap-2 font-medium">
                    <Building2 className="h-4 w-4 text-gray-400" />
                    {letter.company_name}
                  </p>
                  <p className="text-xs text-gray-500">
                    {letter.file_name} · code {letter.verification_code.slice(0, 8)}…
                  </p>
                </div>
                {letter.is_verified ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                    <BadgeCheck className="h-3 w-3" /> Verified
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700">
                    <Clock3 className="h-3 w-3" /> Awaiting verification
                  </span>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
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

function NotificationsPanel({
  notifications,
  unreadCount,
  filter,
  onFilterChange,
  onMarkRead,
  onMarkUnread,
  onMarkAllRead,
  onClearRead,
  hasMore,
  onLoadMore,
}: {
  notifications: NotificationItem[];
  unreadCount: number;
  filter: { unreadOnly?: boolean; category?: string };
  onFilterChange: (next: { unreadOnly?: boolean; category?: string }) => void;
  onMarkRead: (id: number) => void;
  onMarkUnread: (id: number) => void;
  onMarkAllRead: () => void;
  onClearRead: () => void;
  hasMore: boolean;
  onLoadMore: () => void;
}) {
  const filters = [
    {
      key: "all",
      label: "All",
      active: !filter.unreadOnly && !filter.category,
      apply: () => onFilterChange({}),
    },
    {
      key: "unread",
      label: "Unread",
      active: Boolean(filter.unreadOnly && !filter.category),
      apply: () => onFilterChange({ unreadOnly: true }),
    },
    {
      key: "verification",
      label: "Verification",
      active: filter.category === "verification" && !filter.unreadOnly,
      apply: () =>
        onFilterChange(
          filter.category === "verification" ? {} : { category: "verification" },
        ),
    },
    {
      key: "offer",
      label: "Offers",
      active: filter.category === "offer" && !filter.unreadOnly,
      apply: () =>
        onFilterChange(filter.category === "offer" ? {} : { category: "offer" }),
    },
    {
      key: "drive",
      label: "Drives",
      active: filter.category === "drive" && !filter.unreadOnly,
      apply: () =>
        onFilterChange(filter.category === "drive" ? {} : { category: "drive" }),
    },
  ];
  const hasRead = notifications.some((notification) => notification.is_read);

  return (
    <section className="panel p-5">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-semibold">Notifications</h2>
          <p className="text-xs text-gray-500">
            Approval outcomes, offer responses and deadline reminders for your account.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onMarkAllRead}
            disabled={unreadCount === 0}
            className="btn-outline text-xs disabled:cursor-not-allowed disabled:opacity-50"
          >
            <CheckCircle2 className="mr-1.5 h-3.5 w-3.5" /> Mark all read
          </button>
          <button
            type="button"
            onClick={onClearRead}
            disabled={!hasRead}
            className="btn-outline text-xs disabled:cursor-not-allowed disabled:opacity-50"
            title="Delete every read notification from your inbox"
          >
            <Trash2 className="mr-1.5 h-3.5 w-3.5" /> Clear read
          </button>
        </div>
      </div>

      <div className="mb-4 flex flex-wrap gap-1.5" role="group" aria-label="Filter notifications">
        {filters.map((chip) => (
          <button
            key={chip.key}
            type="button"
            onClick={chip.apply}
            aria-pressed={chip.active}
            className={`rounded-full px-2.5 py-1 text-xs font-medium transition-colors ${
              chip.active
                ? "bg-indigo-100 text-indigo-700"
                : "bg-gray-50 text-gray-500 hover:bg-gray-100"
            }`}
          >
            {chip.label}
          </button>
        ))}
      </div>

      {notifications.length === 0 ? (
        <div className="rounded-lg border border-dashed border-gray-200 px-4 py-10 text-center">
          <Bell className="mx-auto h-6 w-6 text-gray-300" />
          <p className="mt-2 text-sm font-medium text-gray-600">
            {filter.unreadOnly
              ? "No unread notifications"
              : filter.category
                ? "Nothing in this category yet"
                : "No notifications yet"}
          </p>
          <p className="mt-0.5 text-xs text-gray-400">
            {filter.unreadOnly
              ? "You're all caught up."
              : "Updates about your submissions, offers and drives will appear here."}
          </p>
        </div>
      ) : (
        <>
          <ul className="space-y-2">
            {notifications.map((notification) => {
              const urgent =
                notification.severity === "warning" || notification.severity === "critical";
              const positive = notification.severity === "success";
              return (
                <li key={notification.id}>
                  <div
                    className={`flex items-start gap-2 rounded-lg border px-4 py-3 transition-colors ${
                      notification.is_read
                        ? "border-gray-100 bg-white hover:bg-gray-50"
                        : "border-indigo-100 bg-indigo-50/50 hover:bg-indigo-50"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => onMarkRead(notification.id)}
                      className="flex min-w-0 flex-1 items-start gap-3 text-left"
                    >
                      <span
                        className={`mt-1.5 inline-block h-2 w-2 shrink-0 rounded-full ${
                          notification.is_read
                            ? "bg-transparent"
                            : urgent
                              ? "bg-amber-500"
                              : positive
                                ? "bg-emerald-500"
                                : "bg-indigo-500"
                        }`}
                        aria-hidden="true"
                      />
                      <span className="min-w-0 flex-1">
                        <span
                          className={`block text-sm ${
                            notification.is_read
                              ? "font-medium text-gray-700"
                              : "font-semibold text-gray-900"
                          }`}
                        >
                          {notification.title}
                        </span>
                        <span className="mt-0.5 block text-xs leading-relaxed text-gray-600">
                          {notification.message}
                        </span>
                        <span className="mt-1 block text-[11px] text-gray-400">
                          {new Date(notification.created_at).toLocaleString()}
                          {!notification.is_read && (
                            <span className="ml-2 font-semibold text-indigo-600">
                              Click to mark read
                            </span>
                          )}
                        </span>
                      </span>
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        notification.is_read
                          ? onMarkUnread(notification.id)
                          : onMarkRead(notification.id)
                      }
                      aria-label={
                        notification.is_read ? "Mark as unread" : "Mark as read"
                      }
                      title={notification.is_read ? "Mark as unread" : "Mark as read"}
                      className="mt-0.5 shrink-0 rounded-md p-1.5 text-gray-400 hover:bg-white hover:text-indigo-600"
                    >
                      {notification.is_read ? (
                        <Circle className="h-3.5 w-3.5" />
                      ) : (
                        <CheckCircle2 className="h-3.5 w-3.5" />
                      )}
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
          {hasMore && (
            <button
              type="button"
              onClick={onLoadMore}
              className="btn-outline mt-3 w-full justify-center text-xs"
            >
              Load more
            </button>
          )}
        </>
      )}
    </section>
  );
}
