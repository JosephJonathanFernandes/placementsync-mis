import axios, { AxiosInstance } from "axios";
import type {
  EmailOut,
  EmailUploadResult,
  ExtractionResultWithEmail,
  ExtractionResultOut,
  ApprovalAction,
  PlacementRecordWithDetails,
  PlacementRecordCorrection,
  DashboardStats,
  GmailConnectionStatus,
  GmailProcessSummary,
  GmailLabel,
  GmailMessageSummary,
  AuditLogOut,
  UserOut,
  UserCreate,
  UserUpdate,
  LoginRequest,
  Token,
  SchedulerStatus,
  PollStatus,
  StudentProfile,
  StudentDashboard,
  TrackedApplication,
  Submission,
  OfferLetter,
  Drive,
  DriveApplication,
  VerificationSummary,
  AnalyticsDashboard,
  AnalyticsSeries,
  AuditVerification,
  StudentRosterPage,
  StudentDetailOut,
  StudentRosterUpdate,
  RosterImportResult,
  InstitutionReport,
  PublicPlacementStats,
  PlacementPolicy,
  PlacementPolicyUpdate,
  PolicyCheckResult,
  OfferAnalytics,
  OfferStatusResponse,
  OfferStatusUpdate,
  StudentPolicyCheck,
  NotificationItem,
  NotificationListParams,
  ReminderRunSummary,
} from "@/types";

const api: AxiosInstance = axios.create({
  baseURL: "/api",
  headers: { "Content-Type": "application/json" },
});

// ---------------------------------------------------------------------------
// Auth token helpers
// ---------------------------------------------------------------------------

const TOKEN_KEY = "placementsync_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(TOKEN_KEY, token);
}

export function removeToken(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
}

// Request interceptor: attach auth token to every request
api.interceptors.request.use((config) => {
  const token = getToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Response interceptor: handle 401 by clearing token and redirecting to login
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      removeToken();
      if (typeof window !== "undefined") {
        window.location.href = "/login";
      }
    }
    return Promise.reject(error);
  }
);

// ---------------------------------------------------------------------------
// Auth service
// ---------------------------------------------------------------------------

export const authService = {
  login: (data: LoginRequest) => api.post<Token>("/auth/login", data),

  register: (data: UserCreate) => api.post<UserOut>("/auth/register", data),

  me: () => api.get<UserOut>("/auth/me"),

  logout: () => api.post<{ message: string }>("/auth/logout"),

  listUsers: () => api.get<UserOut[]>("/auth/users"),

  getUser: (id: number) => api.get<UserOut>(`/auth/users/${id}`),

  updateUser: (id: number, data: UserUpdate) =>
    api.put<UserOut>(`/auth/users/${id}`, data),

  deleteUser: (id: number) =>
    api.delete<{ message: string }>(`/auth/users/${id}`),
};

// ---------------------------------------------------------------------------
// Email service
// ---------------------------------------------------------------------------

export const emailService = {
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return api.post<EmailUploadResult>("/emails/upload", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
  },
  list: () => api.get<EmailOut[]>("/emails"),
  get: (id: number) => api.get<EmailOut>(`/emails/${id}`),
};

// ---------------------------------------------------------------------------
// Extraction service
// ---------------------------------------------------------------------------

export const extractionService = {
  run: (emailId: number) =>
    api.post<ExtractionResultOut>(`/extraction/run/${emailId}`),
  listPending: () => api.get<ExtractionResultWithEmail[]>("/extraction/pending"),
  get: (id: number) =>
    api.get<ExtractionResultWithEmail>(`/extraction/${id}`),
  approve: (id: number, action: ApprovalAction) =>
    api.post<ExtractionResultOut>(`/extraction/${id}/approve`, action),
  reject: (id: number, action: ApprovalAction) =>
    api.post<ExtractionResultOut>(`/extraction/${id}/reject`, action),

  bulkApprove: (resultIds: number[], editedCompany?: string) =>
    api.post<{
      message: string;
      approved_count: number;
      errors: string[];
    }>("/extraction/bulk/approve", {
      result_ids: resultIds,
      edited_company: editedCompany,
    }),

  bulkReject: (resultIds: number[]) =>
    api.post<{
      message: string;
      rejected_count: number;
    }>("/extraction/bulk/reject", { result_ids: resultIds }),
};

// ---------------------------------------------------------------------------
// Records service
// ---------------------------------------------------------------------------

export const recordsService = {
  list: (params?: {
    company?: string;
    branch?: string;
    status?: string;
    offer_status?: string;
    skip?: number;
    limit?: number;
  }) => api.get<PlacementRecordWithDetails[]>("/records", { params }),
  stats: (params?: {
    company?: string;
    branch?: string;
    status?: string;
    date_from?: string;
    date_to?: string;
  }) => api.get<DashboardStats>("/records/stats", { params }),
  correct: (id: number, data: PlacementRecordCorrection) =>
    api.patch<PlacementRecordWithDetails>(`/records/${id}`, data),
  updateOfferStatus: (id: number, data: OfferStatusUpdate) =>
    api.patch<OfferStatusResponse>(`/records/${id}/offer-status`, data),
};

// ---------------------------------------------------------------------------
// Offer policy (Phase 24)
// ---------------------------------------------------------------------------

export const policyService = {
  get: () => api.get<PlacementPolicy>("/policy"),
  update: (data: PlacementPolicyUpdate) =>
    api.put<PlacementPolicy>("/policy", data),
  check: (params: { student_id: number; package?: string; exclude_record_id?: number }) =>
    api.get<PolicyCheckResult>("/policy/check", { params }),
};

// ---------------------------------------------------------------------------
// Excel service
// ---------------------------------------------------------------------------

export const excelService = {
  export: (params?: {
    company?: string;
    branch?: string;
    status?: string;
    offer_status?: string;
  }) => api.get("/excel/export", { params, responseType: "blob" }),
  download: () => api.get("/excel/download", { responseType: "blob" }),
};

// ---------------------------------------------------------------------------
// Gmail auth service
// ---------------------------------------------------------------------------

export const gmailAuthService = {
  authorize: () =>
    api.get<{ authorization_url: string; state: string }>(
      "/auth/gmail/authorize"
    ),
  status: () => api.get<GmailConnectionStatus>("/auth/gmail/status"),
  disconnect: () => api.post<{ message: string }>("/auth/gmail/disconnect"),
};

// ---------------------------------------------------------------------------
// Gmail service
// ---------------------------------------------------------------------------

export const gmailService = {
  listMessages: (params?: {
    query?: string;
    max_results?: number;
    label_ids?: string;
  }) =>
    api.get<{
      query: string;
      count: number;
      messages: GmailMessageSummary[];
    }>("/gmail/messages", { params }),
  listLabels: () => api.get<{ labels: GmailLabel[] }>("/gmail/labels"),
  process: (params?: {
    query?: string;
    max_results?: number;
    label_ids?: string;
  }) =>
    api.post<{ message: string; summary: GmailProcessSummary }>(
      "/gmail/process",
      {},
      { params }
    ),
};

// ---------------------------------------------------------------------------
// Audit service
// ---------------------------------------------------------------------------

export const auditService = {
  list: (params?: {
    skip?: number;
    limit?: number;
    table_name?: string;
    action?: string;
  }) => api.get<AuditLogOut[]>("/audit", { params }),
  summary: () =>
    api.get<Record<string, Record<string, number>>>("/audit/summary"),
  verify: () => api.get<AuditVerification>("/audit/verify"),
};

// ---------------------------------------------------------------------------
// Student roster (Phase 23)
// ---------------------------------------------------------------------------

export const studentsService = {
  list: (params?: {
    search?: string;
    branch?: string;
    academic_year?: string;
    is_active?: boolean;
    skip?: number;
    limit?: number;
  }) => api.get<StudentRosterPage>("/students", { params }),
  template: () =>
    api.get<Blob>("/students/template", { responseType: "blob" }),
  detail: (id: number) => api.get<StudentDetailOut>(`/students/${id}`),
  update: (id: number, data: StudentRosterUpdate) =>
    api.put<StudentDetailOut>(`/students/${id}`, data),
  importRoster: (file: File, dryRun = false) => {
    const form = new FormData();
    form.append("file", file);
    return api.post<RosterImportResult>("/students/import", form, {
      params: { dry_run: dryRun },
      headers: { "Content-Type": "multipart/form-data" },
    });
  },
};

// ---------------------------------------------------------------------------
// Backup service
// ---------------------------------------------------------------------------

export const backupService = {
  database: () =>
    api.post<Blob>("/backup/database", {}, { responseType: "blob" }),
  excel: () => api.post<Blob>("/backup/excel", {}, { responseType: "blob" }),
  restore: () =>
    api.post<{ message: string; steps: string[]; note: string }>(
      "/backup/restore",
      {}
    ),
};

// ---------------------------------------------------------------------------
// Reports service
// ---------------------------------------------------------------------------

export const reportsService = {
  placement: (params?: {
    company?: string;
    branch?: string;
    status?: string;
    date_from?: string;
    date_to?: string;
  }) =>
    api.get<Blob>("/reports/placement", {
      params,
      responseType: "blob",
    }),
  company: (companyName: string) =>
    api.get<Blob>(`/reports/company/${encodeURIComponent(companyName)}`, {
      responseType: "blob",
    }),
  branch: (branchName: string) =>
    api.get<Blob>(`/reports/branch/${encodeURIComponent(branchName)}`, {
      responseType: "blob",
    }),
  institution: (academicYear?: string) =>
    api.get<Blob>("/reports/institution", {
      params: academicYear ? { academic_year: academicYear } : {},
      responseType: "blob",
    }),
};

// ---------------------------------------------------------------------------
// Scheduler service
// ---------------------------------------------------------------------------

export const schedulerService = {
  status: () => api.get<SchedulerStatus>("/scheduler/status"),
  start: () => api.post<{ message: string; running: boolean }>("/scheduler/start"),
  stop: () => api.post<{ message: string; running: boolean }>("/scheduler/stop"),
  poll: () =>
    api.post<{ message: string; summary: GmailProcessSummary }>("/scheduler/poll"),
  pollStatus: () => api.get<PollStatus>("/scheduler/poll-status"),
  updatePollStatus: (data: {
    polling_enabled?: boolean;
    poll_interval_minutes?: number;
  }) =>
    api.post<PollStatus>("/scheduler/poll-status", data),
};

// ---------------------------------------------------------------------------
// Bulk extraction operations
// ---------------------------------------------------------------------------

export const bulkExtractionService = {
  approve: (resultIds: number[], editedCompany?: string) =>
    api.post<{
      message: string;
      approved_count: number;
      errors: string[];
    }>("/extraction/bulk/approve", { result_ids: resultIds, edited_company: editedCompany }),

  reject: (resultIds: number[]) =>
    api.post<{
      message: string;
      rejected_count: number;
    }>("/extraction/bulk/reject", { result_ids: resultIds }),
};

// ---------------------------------------------------------------------------
// Student portal (Phase 21)
//
// Students get their own token and their own axios instance so a student
// session can never be mistaken for a staff session.
// ---------------------------------------------------------------------------

const STUDENT_TOKEN_KEY = "placementsync_student_token";
const STUDENT_PROFILE_KEY = "placementsync_student_profile";

export const studentApi: AxiosInstance = axios.create({
  baseURL: "/api",
  headers: { "Content-Type": "application/json" },
});

export function getStudentToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(STUDENT_TOKEN_KEY);
}

export function setStudentSession(token: string, profile: unknown): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(STUDENT_TOKEN_KEY, token);
  localStorage.setItem(STUDENT_PROFILE_KEY, JSON.stringify(profile));
}

export function removeStudentSession(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(STUDENT_TOKEN_KEY);
  localStorage.removeItem(STUDENT_PROFILE_KEY);
}

studentApi.interceptors.request.use((config) => {
  const token = getStudentToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

studentApi.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      removeStudentSession();
      if (typeof window !== "undefined" && !window.location.pathname.startsWith("/student/login")) {
        window.location.href = "/student/login";
      }
    }
    return Promise.reject(error);
  },
);

export const studentAuthService = {
  register: (data: {
    email: string;
    password: string;
    name: string;
    roll_number: string;
    branch?: string;
    academic_year?: string;
    cgpa?: string;
    phone?: string;
  }) => studentApi.post<StudentProfile>("/auth/student/register", data),

  login: (data: { email: string; password: string }) =>
    studentApi.post<Token>("/auth/student/login", data),

  me: () => studentApi.get<StudentProfile>("/student/profile"),
};

export const studentService = {
  profile: () => studentApi.get<StudentProfile>("/student/profile"),
  dashboard: () => studentApi.get<StudentDashboard>("/student/dashboard"),

  tracked: () => studentApi.get<TrackedApplication[]>("/student/placements"),
  addTracked: (data: {
    company_name: string;
    job_role?: string;
    package?: string;
    selection_date?: string;
    status?: string;
  }) => studentApi.post<TrackedApplication>("/student/placements", data),
  updateTracked: (id: number, data: { status?: string }) =>
    studentApi.put<TrackedApplication>(`/student/placements/${id}`, data),
  deleteTracked: (id: number) =>
    studentApi.delete<{ message: string }>(`/student/placements/${id}`),

  submit: (data: {
    company_name: string;
    job_role?: string;
    package?: string;
    selection_date?: string;
    status?: string;
  }) => studentApi.post<Submission>("/student/submissions", data),
  submissions: () => studentApi.get<Submission[]>("/student/submissions"),
  officialRecords: () =>
    studentApi.get<Submission[]>("/student/official-records"),
  offerPolicy: (packageValue?: string) =>
    studentApi.get<StudentPolicyCheck>("/student/offer-policy", {
      params: packageValue ? { package: packageValue } : {},
    }),
  respondToOffer: (
    recordId: number,
    data: { offer_status: "accepted" | "declined"; note?: string },
  ) =>
    studentApi.post<Submission>(`/student/offers/${recordId}/respond`, data),

  offerLetters: () => studentApi.get<OfferLetter[]>("/student/offer-letters"),
  uploadOfferLetter: (companyName: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return studentApi.post<{
      message: string;
      offer_letter_id: number;
      verification_code: string;
    }>("/student/offer-letters", form, {
      params: { company_name: companyName },
      headers: { "Content-Type": "multipart/form-data" },
    });
  },
  verifyOfferLetter: (code: string) =>
    studentApi.get<{
      valid: boolean;
      company_name: string | null;
      student_name: string | null;
      student_roll_number: string | null;
      message: string;
    }>(`/student/verify/${code}`),
};

// ---------------------------------------------------------------------------
// Persistent notifications (Phase 26)
//
// Staff and students share the endpoints; each axios instance carries its own
// token, and the backend scopes every row to the caller.
// ---------------------------------------------------------------------------

export const notificationService = {
  list: (params?: NotificationListParams) =>
    api.get<NotificationItem[]>("/notifications", { params }),
  unreadCount: () => api.get<{ unread: number }>("/notifications/unread-count"),
  markRead: (id: number) => api.post<NotificationItem>(`/notifications/${id}/read`),
  markUnread: (id: number) =>
    api.post<NotificationItem>(`/notifications/${id}/unread`),
  markAllRead: () =>
    api.post<{ updated: number; unread: number }>("/notifications/read-all"),
  clearRead: () =>
    api.delete<{ deleted: number; unread: number }>("/notifications/read"),
  runReminders: (asOf?: string) =>
    api.post<ReminderRunSummary>("/notifications/reminders/run", null, {
      params: asOf ? { as_of: asOf } : {},
    }),
};

export const studentNotificationService = {
  list: (params?: NotificationListParams) =>
    studentApi.get<NotificationItem[]>("/notifications", { params }),
  unreadCount: () => studentApi.get<{ unread: number }>("/notifications/unread-count"),
  markRead: (id: number) =>
    studentApi.post<NotificationItem>(`/notifications/${id}/read`),
  markUnread: (id: number) =>
    studentApi.post<NotificationItem>(`/notifications/${id}/unread`),
  markAllRead: () =>
    studentApi.post<{ updated: number; unread: number }>("/notifications/read-all"),
  clearRead: () =>
    studentApi.delete<{ deleted: number; unread: number }>("/notifications/read"),
};

// ---------------------------------------------------------------------------
// Placement drives
// ---------------------------------------------------------------------------

export const driveService = {
  list: () => api.get<Drive[]>("/drives"),
  open: () => api.get<Drive[]>("/drives/open"),
  create: (data: Record<string, unknown>) => api.post<Drive>("/drives", data),
  update: (id: number, data: Record<string, unknown>) =>
    api.put<Drive>(`/drives/${id}`, data),
  remove: (id: number) => api.delete<{ message: string }>(`/drives/${id}`),

  studentOpen: () => studentApi.get<Drive[]>("/drives/open"),
  apply: (driveId: number) =>
    studentApi.post<DriveApplication>(`/drives/${driveId}/apply`),
  withdraw: (driveId: number) =>
    studentApi.delete<{ message: string; drive_id: number }>(
      `/drives/${driveId}/applications/me`,
    ),
  myApplications: () =>
    studentApi.get<DriveApplication[]>("/drives/my/applications"),

  applications: (driveId: number) =>
    api.get<DriveApplication[]>(`/drives/${driveId}/applications`),
  advance: (driveId: number, applicationId: number, status: string) =>
    api.patch<DriveApplication>(
      `/drives/${driveId}/applications/${applicationId}`,
      { status },
    ),
};

// ---------------------------------------------------------------------------
// Verification queue (officer)
// ---------------------------------------------------------------------------

export const verificationService = {
  summary: () => api.get<VerificationSummary>("/verification/summary"),

  submissions: (status = "pending") =>
    api.get<Array<Submission & { student_name: string | null; roll_number: string | null; branch: string | null }>>(
      "/verification/submissions",
      { params: { approval_status: status } },
    ),
  approveSubmission: (id: number, override = false, reason?: string) =>
    api.post<{ message: string }>(`/verification/submissions/${id}/approve`, null, {
      params: override ? { override: true, reason } : {},
    }),
  rejectSubmission: (id: number, reason?: string) =>
    api.post<{ message: string }>(`/verification/submissions/${id}/reject`, null, {
      params: { reason },
    }),

  offerLetters: (verified?: boolean) =>
    api.get<OfferLetter[]>("/verification/offer-letters", {
      params: verified === undefined ? {} : { verified },
    }),
  verifyLetter: (id: number, notes?: string) =>
    api.post<{ message: string; verification_code: string }>(
      `/verification/offer-letters/${id}/verify`,
      null,
      { params: { notes } },
    ),
  rejectLetter: (id: number, notes?: string) =>
    api.post<{ message: string }>(`/verification/offer-letters/${id}/reject`, null, {
      params: { notes },
    }),

  students: (params?: { verified?: boolean; search?: string }) =>
    api.get<StudentProfile[]>("/verification/students", { params }),
  verifyStudent: (id: number, isVerified = true) =>
    api.post<{ message: string; is_verified: boolean }>(
      `/verification/students/${id}/verify`,
      null,
      { params: { is_verified: isVerified } },
    ),
};

// ---------------------------------------------------------------------------
// Analytics
// ---------------------------------------------------------------------------

export const analyticsService = {
  dashboard: () => api.get<AnalyticsDashboard>("/analytics/dashboard"),
  trends: (months = 12) =>
    api.get<AnalyticsSeries>("/analytics/trends", { params: { months } }),
  packages: () => api.get<Record<string, number>>("/analytics/packages"),
  repeat: () =>
    api.get<Array<{ company: string; placements: number }>>(
      "/analytics/companies/repeat",
    ),
  years: () => api.get<AnalyticsSeries>("/analytics/years"),
  branches: () =>
    api.get<
      Array<{
        branch: string;
        average_package: number;
        highest_package: number;
        count: number;
      }>
    >("/analytics/branches"),
  funnel: () =>
    api.get<{
      stages: Array<{ stage: string; count: number }>;
      submissions: { pending: number; approved: number; rejected: number };
    }>("/analytics/funnel"),
  institution: (academicYear?: string) =>
    api.get<InstitutionReport>("/analytics/institution", {
      params: academicYear ? { academic_year: academicYear } : {},
    }),
  offers: (academicYear?: string) =>
    api.get<OfferAnalytics>("/analytics/offers", {
      params: academicYear ? { academic_year: academicYear } : {},
    }),
};

// ---------------------------------------------------------------------------
// Public statistics (Phase 23)
//
// A separate axios instance with no auth interceptor and no 401 redirect: the
// public stats page is viewable without signing in, and a stale staff token
// must not bounce a visitor to the login screen.
// ---------------------------------------------------------------------------

const publicApi: AxiosInstance = axios.create({
  baseURL: "/api",
  headers: { "Content-Type": "application/json" },
});

export const publicService = {
  placementStats: (academicYear?: string) =>
    publicApi.get<PublicPlacementStats>("/public/placement-stats", {
      params: academicYear ? { academic_year: academicYear } : {},
    }),
};

// ---------------------------------------------------------------------------
// Bulk import
// ---------------------------------------------------------------------------

export const bulkImportService = {
  template: () =>
    api.get<Blob>("/bulk-import/template", { responseType: "blob" }),
  csv: (companyName: string, file: File, status = "Selected") => {
    const form = new FormData();
    form.append("file", file);
    return api.post<{
      imported: number;
      skipped_duplicates: number;
      errors: string[];
      total: number;
    }>("/bulk-import/csv", form, {
      params: { company_name: companyName, status },
      headers: { "Content-Type": "multipart/form-data" },
    });
  },
};

export default api;
