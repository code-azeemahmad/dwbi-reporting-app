/** Types mirroring the backend's Pydantic response schemas (backend/app/schemas). */

export type RoleName =
  "teacher" | "chairman" | "system_admin" | "maintenance_officer";

export type IssueStatus =
  | "submitted"
  | "under_review"
  | "approved"
  | "assigned"
  | "in_progress"
  | "resolved"
  | "closed"
  | "rejected"
  | "duplicate";

export type IssuePriority = "low" | "medium" | "high" | "critical";
export type CommentVisibility = "internal" | "reporter_visible" | "maintenance";

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface RoleGrant {
  role: RoleName;
  department_id: string | null;
  department_name: string | null;
}

export interface Me {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  roles: RoleGrant[];
}

export interface Department {
  id: string;
  name: string;
  code: string;
  description: string | null;
  is_active: boolean;
  email_domains: string[];
  created_at: string;
}

export interface Building {
  id: string;
  department_id: string;
  name: string;
  address: string | null;
  is_active: boolean;
}

export interface Floor {
  id: string;
  building_id: string;
  name: string;
  floor_number: number;
  is_active: boolean;
}

export interface Room {
  id: string;
  floor_id: string;
  room_number: string;
  room_name: string | null;
  is_active: boolean;
}

export interface Category {
  id: string;
  name: string;
  description: string | null;
  is_financial: boolean;
  is_active: boolean;
  /** Ready-made report text filled in when this category is picked. */
  template_title: string | null;
  template_description: string | null;
}

export interface PersonRef {
  id: string;
  full_name: string;
}

export interface IssueListItem {
  id: string;
  issue_number: string;
  title: string;
  status: IssueStatus;
  priority: IssuePriority;
  department_code: string;
  category_name: string;
  location: string;
  reporter_name: string;
  created_at: string;
  updated_at: string;
  is_delayed: boolean;
}

export interface IssuePermissions {
  allowed_transitions: IssueStatus[];
  can_edit: boolean;
  can_comment: boolean;
  can_comment_internal: boolean;
  can_comment_maintenance: boolean;
  can_add_images: boolean;
  can_remove_any_image: boolean;
  can_add_documents: boolean;
  can_set_priority: boolean;
  can_assign: boolean;
  can_update_workers: boolean;
}

/** The maintenance officer who has the issue now. */
export interface Assignment {
  officer: PersonRef;
  /** False once they have left: someone else has to take over. */
  officer_available: boolean;
  /** For the officer; empty for the reporter. */
  instructions: string | null;
  worker_count: number | null;
  assigned_at: string;
  started_at: string | null;
}

export interface MaintenanceOfficer extends PersonRef {
  open_jobs: number;
}

export interface IssueDetail {
  id: string;
  issue_number: string;
  title: string;
  description: string;
  status: IssueStatus;
  priority: IssuePriority;
  department: { id: string; name: string; code: string };
  building: { id: string; name: string } | null;
  floor: { id: string; name: string } | null;
  room: { id: string; name: string } | null;
  category: { id: string; name: string; is_financial: boolean };
  reporter: PersonRef;
  estimated_cost: string | null;
  requested_budget: string | null;
  justification: string | null;
  duplicate_of: { id: string; issue_number: string } | null;
  assignment: Assignment | null;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  closed_at: string | null;
  is_delayed: boolean;
  image_count: number;
  /** How many more photos, videos and documents fit, together. */
  remaining_files: number;
  permissions: IssuePermissions;
}

export interface StatusHistoryEntry {
  id: string;
  old_status: IssueStatus | null;
  new_status: IssueStatus;
  reason: string | null;
  changed_by: PersonRef;
  created_at: string;
}

export interface IssueChange {
  id: string;
  field: "priority" | "category" | "officer" | "workers";
  old_value: string;
  new_value: string;
  changed_by: PersonRef;
  created_at: string;
}

export interface IssueImage {
  id: string;
  original_filename: string;
  content_type: string;
  file_size: number;
  uploaded_by: PersonRef;
  created_at: string;
  /** Short-lived link; null when the stored file is missing. */
  url: string | null;
}

/** Supporting PDF; `url` is a short-lived download link. */
export type IssueDocument = IssueImage;

export interface UploadResult {
  id: string;
  original_filename: string;
  content_type: string;
  file_size: number;
  expires_at: string;
  preview_url: string;
}

export interface Comment {
  id: string;
  content: string;
  visibility: CommentVisibility;
  author: PersonRef;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  issue_id: string | null;
  issue_number: string | null;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface UserRecord {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  created_at: string;
  roles: RoleGrant[];
}

export interface CountItem {
  key: string;
  label: string;
  count: number;
}

export interface TeacherDashboard {
  total: number;
  pending: number;
  in_progress: number;
  resolved: number;
  closed_without_action: number;
  recent: IssueListItem[];
}

export interface ManagementDashboard {
  total: number;
  new: number;
  under_review: number;
  approved: number;
  assigned: number;
  in_progress: number;
  critical_open: number;
  delayed: number;
  recent: IssueListItem[];
}

export interface ChairmanDashboard {
  total: number;
  open: number;
  resolved: number;
  delayed_count: number;
  average_resolution_days: number | null;
  by_status: CountItem[];
  by_priority: CountItem[];
  by_category: CountItem[];
  by_room: CountItem[];
  trend: { month: string; reported: number; resolved: number }[];
  critical_unresolved: IssueListItem[];
  delayed: IssueListItem[];
  recent: IssueListItem[];
}

export interface MaintenanceDashboard {
  new: number;
  in_progress: number;
  delayed: number;
  finished: number;
  /** On all running jobs together. */
  workers: number;
  jobs: IssueListItem[];
}

export interface AdminDashboard {
  users: number;
  active_users: number;
  departments: number;
  departments_without_chairman: number;
  buildings: number;
  floors: number;
  rooms: number;
  categories: number;
  issues: number;
}

export interface SignupDepartment {
  id: string;
  name: string;
}

export interface CodeSent {
  email: string;
  expires_in_seconds: number;
  resend_after_seconds: number;
}

export interface SessionInfo {
  id: string;
  started_at: string;
  last_used_at: string;
  expires_at: string;
  user_agent: string | null;
  ip_address: string | null;
  current: boolean;
}
