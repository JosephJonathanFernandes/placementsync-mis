export interface ExtractedStudent {
  name: string;
  registration_number?: string | null;
  branch?: string | null;
  job_role?: string | null;
  package?: string | null;
  confidence?: number;
}

export interface EmailOut {
  id: number;
  email_id: string;
  subject: string | null;
  sender: string | null;
  source: string;
  is_processed: boolean;
  received_at: string | null;
  created_at: string;
}

export interface EmailUploadResult {
  email_id: number;
  external_email_id: string;
  subject: string | null;
  sender: string | null;
  body_preview: string | null;
  message: string;
}

export interface ExtractionResultOut {
  id: number;
  email_id: number;
  company_name: string | null;
  confidence: number; // 0 - 1
  review_status: "pending" | "approved" | "rejected";
  extracted_students: ExtractedStudent[];
  raw_extraction: Record<string, unknown>;
  missing_fields: string[];
  warnings: string[];
  created_at: string;
}

export interface ExtractionResultWithEmail extends ExtractionResultOut {
  email_subject: string | null;
  email_sender: string | null;
  email_body: string | null;
}

export interface ApprovalAction {
  action: "approve" | "reject";
  edited_students?: ExtractedStudent[];
  edited_company?: string;
  notes?: string;
}

export type OfferStatus = "offered" | "accepted" | "declined" | "joined" | "revoked";

export interface PlacementRecordCorrection {
  job_role?: string | null;
  package?: string | null;
  selection_date?: string | null;
  status?: string;
}

export interface PlacementRecordWithDetails {
  id: number;
  student_id: number;
  company_id: number;
  job_role: string | null;
  package: string | null;
  selection_date: string | null;
  status: string;
  approval_status: string;
  email_id: number | null;
  extraction_result_id: number | null;
  approved_at: string | null;
  approved_by: string | null;
  offer_status: OfferStatus;
  offer_deadline: string | null;
  joining_date: string | null;
  offer_status_note: string | null;
  offer_status_updated_at: string | null;
  offer_status_updated_by: string | null;
  created_at: string;
  updated_at: string;
  student_name: string | null;
  student_registration_number: string | null;
  student_branch: string | null;
  company_name: string | null;
}

export interface PlacementPolicy {
  one_offer_policy: boolean;
  dream_offer_threshold: number | null;
  dream_offer_delta: number | null;
  policy_note: string | null;
  updated_by: string | null;
  updated_at: string | null;
}

export interface PlacementPolicyUpdate {
  one_offer_policy?: boolean;
  dream_offer_threshold?: number | null;
  dream_offer_delta?: number | null;
  policy_note?: string | null;
}

export interface PolicyCheckResult {
  allowed: boolean;
  reason: string;
  new_package: number | null;
  best_current_package: number | null;
  active_offer_count: number;
  active_offers: Array<{
    id: number;
    company_name: string | null;
    job_role: string | null;
    package: string | null;
    offer_status: OfferStatus;
    offer_deadline: string | null;
    joining_date: string | null;
  }>;
  policy: {
    one_offer_policy: boolean;
    dream_offer_threshold: number | null;
    dream_offer_delta: number | null;
    policy_note: string | null;
  };
}

export interface SubmissionPolicyPreview {
  one_offer_policy: boolean;
  allowed: boolean;
  reason: string;
  best_current_package: number | null;
  active_offer_count: number;
}

export interface StudentPolicyCheck {
  register_linked: boolean;
  allowed: boolean;
  reason: string;
  new_package: number | null;
  best_current_package: number | null;
  active_offer_count: number;
  active_offers: PolicyCheckResult["active_offers"];
  policy: {
    one_offer_policy: boolean;
    dream_offer_threshold: number | null;
    dream_offer_delta: number | null;
    policy_note: string | null;
    updated_by?: string | null;
    updated_at?: string | null;
  };
}

export interface OfferStatusResponse {
  id: number;
  company_name: string | null;
  job_role: string | null;
  package: string | null;
  approval_status: string;
  offer_status: OfferStatus;
  offer_deadline: string | null;
  joining_date: string | null;
  offer_status_note: string | null;
  offer_status_updated_at: string | null;
  offer_status_updated_by: string | null;
}

export interface OfferStatusUpdate {
  offer_status: OfferStatus | "accepted" | "declined";
  note?: string | null;
  offer_deadline?: string | null;
  joining_date?: string | null;
}

export interface OfferStatusCounts {
  offered: number;
  accepted: number;
  declined: number;
  joined: number;
  revoked: number;
}

export interface OfferLifecycle {
  total_offers: number;
  by_status: OfferStatusCounts;
  students_with_offers: number;
  students_accepted: number;
  students_joined: number;
  acceptance_rate: number;
  joining_rate: number;
}

export interface OfferBreakdownRow {
  branch?: string;
  company?: string;
  offers: number;
  by_status: OfferStatusCounts;
  students_accepted: number;
  students_joined: number;
  acceptance_rate: number;
}

export interface OfferDeadlineRow {
  id: number;
  company_name: string | null;
  student_name: string | null;
  registration_number: string | null;
  job_role: string | null;
  package: string | null;
  offer_status: OfferStatus;
  offer_deadline: string;
  days_left: number;
}

export interface OfferAnalytics extends OfferLifecycle {
  academic_year: string | null;
  scope: string;
  generated_at: string;
  available_academic_years: string[];
  offers_by_status: OfferStatusCounts;
  by_branch: Array<OfferBreakdownRow & { branch: string }>;
  by_company: Array<OfferBreakdownRow & { company: string }>;
  upcoming_deadlines: OfferDeadlineRow[];
}

export interface DashboardStats {
  total_selected_students: number;
  total_unique_placed_students: number;
  total_companies: number;
  pending_email_reviews: number;
  highest_package: number | null;
  average_package: number | null;
  branch_statistics: Array<{ branch: string; count: number }>;
  company_statistics: Array<{ company: string; count: number }>;
  package_distribution: Array<{ range: string; count: number }>;
}

export interface GmailConnectionStatus {
  connected: boolean;
  email_address: string | null;
  scopes: string[];
  token_expiry: string | null;
}

export interface GmailProcessSummary {
  fetched: number;
  stored: number;
  skipped_duplicate: number;
  classified_selection: number;
  created_review_results: number;
  attachment_errors: number;
  errors: number;
}

export interface GmailLabel {
  id: string;
  name: string;
  type: string;
}

export interface GmailMessageSummary {
  id: string;
  thread_id: string;
  snippet: string;
}

export interface AuditLogOut {
  id: number;
  table_name: string;
  record_id: number | null;
  action: string;
  changed_by: string | null;
  changed_at: string | null;
  prev_hash: string | null;
  entry_hash: string | null;
}

export interface AuditVerification {
  valid: boolean;
  algorithm: string;
  genesis_hash: string;
  total_entries: number;
  checked_entries: number;
  first_invalid_id: number | null;
  reason: string | null;
  head_hash: string | null;
  verified_at: string;
}

export interface UserOut {
  id: number;
  username: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface UserCreate {
  username: string;
  email: string;
  password: string;
  role?: string;
}

export interface UserUpdate {
  email?: string;
  role?: string;
  is_active?: boolean;
  password?: string;
}

export interface LoginRequest {
  username: string;
  password: string;
}

export interface Token {
  access_token: string;
  token_type: string;
}

export interface SchedulerStatus {
  running: boolean;
  jobs: SchedulerJob[];
}

export interface SchedulerJob {
  id: string;
  name: string;
  next_run: string | null;
  user_id: number | null;
}

export interface PollStatus {
  polling_enabled: boolean;
  poll_interval_minutes: number;
  last_polled_at: string | null;
}

export interface NotificationMessage {
  type: string;
  [key: string]: any;
}

export interface ReportType {
  type: "placement" | "company" | "branch";
  name?: string;
  filters?: Record<string, string>;
}

// ---------------------------------------------------------------------------
// Student portal (Phase 21)
// ---------------------------------------------------------------------------

export interface StudentProfile {
  id: number;
  name: string;
  email: string;
  roll_number: string;
  branch: string | null;
  academic_year: string | null;
  cgpa: string | null;
  phone: string | null;
  is_verified: boolean;
  register_linked: boolean;
  register_student_name: string | null;
  official_placement_count: number;
}

export interface StudentStats {
  applications_tracked: number;
  submissions_total: number;
  submissions_pending: number;
  official_placements: number;
  offer_letters_uploaded: number;
  offer_letters_verified: number;
}

export interface StudentDashboard {
  student: {
    name: string;
    roll_number: string;
    branch: string | null;
    academic_year: string | null;
    cgpa: string | null;
  };
  register_linked: boolean;
  stats: StudentStats;
  packages: { highest: number | null; average: number | null };
}

export interface Submission {
  id: number;
  company_name: string;
  job_role: string | null;
  package: string | null;
  selection_date: string | null;
  status: string;
  approval_status: "pending" | "approved" | "rejected";
  approved_by: string | null;
  approved_at: string | null;
  offer_status: OfferStatus;
  offer_deadline: string | null;
  joining_date: string | null;
  offer_status_note: string | null;
  offer_status_updated_at: string | null;
  offer_status_updated_by: string | null;
  created_at: string;
  /** Present on pending officer-queue rows only (Phase 25). */
  policy?: SubmissionPolicyPreview | null;
}

export interface TrackedApplication {
  id: number;
  student_id: number;
  company_name: string;
  job_role: string | null;
  package: string | null;
  selection_date: string | null;
  status: string;
  created_at: string;
}

export interface OfferLetter {
  id: number;
  company_name: string;
  file_name: string;
  file_type: string;
  is_verified: boolean;
  verification_code: string;
  verification_notes?: string | null;
  verified_by?: string | null;
  created_at: string;
  student_name?: string | null;
  roll_number?: string | null;
}

export interface Drive {
  id: number;
  company_name: string;
  company_email: string | null;
  company_phone: string | null;
  company_contact_person: string | null;
  job_role: string | null;
  drive_date: string | null;
  registration_start: string | null;
  registration_end: string | null;
  min_cgpa: string | null;
  max_backlogs: string | null;
  eligible_branches: string | null;
  eligible_academic_years: string | null;
  package_min: string | null;
  package_max: string | null;
  job_location: string | null;
  job_type: string;
  has_online_test: boolean;
  has_group_discussion: boolean;
  has_technical_interview: boolean;
  has_hr_interview: boolean;
  has_final_round: boolean;
  status: string;
  created_at: string;
}

export interface DriveApplication {
  id: number;
  drive_id: number;
  student_id: number;
  status: string;
  applied_at: string | null;
  student_name?: string | null;
  roll_number?: string | null;
  branch?: string | null;
  cgpa?: string | null;
}

export interface VerificationSummary {
  pending_submissions: number;
  pending_offer_letters: number;
  unverified_students: number;
}

export interface AnalyticsDashboard {
  total_students: number;
  total_placements: number;
  unique_students_placed: number;
  total_companies: number;
  placement_rate: number;
  highest_package: number | null;
  average_package: number | null;
  portal_accounts: number;
  pending_submissions: number;
  branch_statistics: Array<{ branch: string; count: number }>;
  company_statistics: Array<{ company: string; count: number }>;
}

export interface AnalyticsSeries {
  labels: string[];
  values: number[];
}

// ---------------------------------------------------------------------------
// Student roster (Phase 23)
// ---------------------------------------------------------------------------

export interface StudentRosterOut {
  id: number;
  name: string;
  registration_number: string | null;
  branch: string | null;
  email: string | null;
  phone: string | null;
  cgpa: number | null;
  backlogs: number | null;
  academic_year: string | null;
  is_active: boolean;
  placement_count: number;
  created_at: string;
  updated_at: string;
}

export interface StudentRosterPage {
  total: number;
  items: StudentRosterOut[];
}

export interface PlacementHistoryItem {
  id: number;
  company_name: string | null;
  job_role: string | null;
  package: string | null;
  selection_date: string | null;
  status: string;
  approval_status: string;
  approved_by: string | null;
  offer_status: OfferStatus;
  offer_deadline: string | null;
  joining_date: string | null;
  offer_status_note: string | null;
  created_at: string;
}

export interface StudentDetailOut extends StudentRosterOut {
  placements: PlacementHistoryItem[];
  has_portal_account: boolean;
  portal_verified: boolean | null;
}

export interface StudentRosterUpdate {
  name?: string;
  branch?: string | null;
  email?: string | null;
  phone?: string | null;
  cgpa?: number | null;
  backlogs?: number | null;
  academic_year?: string | null;
  is_active?: boolean;
}

export interface RosterImportPreviewRow {
  row: number;
  action: "create" | "update" | "unchanged";
  registration_number: string;
  name: string | null;
  branch: string | null;
  changed_fields: string[];
}

export interface RosterImportResult {
  dry_run: boolean;
  total_rows: number;
  created: number;
  updated: number;
  unchanged: number;
  skipped: number;
  errors: string[];
  preview: RosterImportPreviewRow[];
  preview_truncated: boolean;
}

// ---------------------------------------------------------------------------
// Institution report / public stats (Phase 23)
// ---------------------------------------------------------------------------

export interface BranchReportRow {
  branch: string;
  students: number;
  active_students?: number;
  placed_students: number;
  offers: number;
  placement_rate: number;
  highest_package: number | null;
  average_package: number | null;
  median_package: number | null;
}

export interface RecruiterReportRow {
  company: string;
  offers: number;
  unique_students: number;
  highest_package: number | null;
  average_package?: number | null;
}

export interface InstitutionOutcomes {
  higher_studies_admitted: number;
  government_jobs_selected: number;
  active_startups: number;
}

interface PlacementReportBase {
  academic_year: string | null;
  scope: string;
  generated_at: string;
  available_academic_years: string[];
  total_students: number;
  placed_students: number;
  total_offers: number;
  placement_rate: number;
  total_recruiters: number;
  highest_package: number | null;
  average_package: number | null;
  median_package: number | null;
  offers_per_student: number;
  offers_per_placed_student: number;
  package_distribution: Record<string, number>;
  branch_stats: BranchReportRow[];
  top_recruiters: RecruiterReportRow[];
  offer_lifecycle: OfferLifecycle;
  outcomes: InstitutionOutcomes;
}

export interface InstitutionReport extends PlacementReportBase {
  source: string;
  active_students: number;
}

export interface PublicPlacementStats extends PlacementReportBase {}

// ---------------------------------------------------------------------------
// Persistent notifications (Phase 26)
// ---------------------------------------------------------------------------

export interface NotificationItem {
  id: number;
  audience: "staff" | "student";
  category: string;
  event_type: string;
  title: string;
  message: string;
  link: string | null;
  severity: string;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationListParams {
  unread_only?: boolean;
  category?: string;
  limit?: number;
  offset?: number;
}

export interface ReminderRunSummary {
  as_of: string;
  created: number;
  offer_reminders: number;
  drive_reminders: number;
  staff_notifications: number;
  student_notifications: number;
}
