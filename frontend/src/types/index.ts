export type UserRole = "HR_ADMIN" | "TRAINER" | "STUDENT";

export interface User {
  id: number;
  full_name: string;
  email: string;
  phone?: string | null;
  role: UserRole;
  is_active: boolean;
  created_at?: string | null;
  last_login_at?: string | null;
  assigned_programme_ids?: number[];
  assigned_batch_ids?: number[];
  enrolled_programme_ids?: number[];
  enrolled_batch_ids?: number[];
}

export interface AttendanceSummary {
  present: number;
  absent: number;
  pending_review: number;
  attendance_rate: number;
}

export interface ProgrammeCard {
  id: number;
  slug: string;
  name: string;
  description: string;
  accent_color: string;
  is_active: boolean;
  total_students: number;
  active_batches: number;
  upcoming_sessions: number;
  attendance_summary: AttendanceSummary;
}

export interface Batch {
  id: number;
  programme_id: number;
  name: string;
  code: string;
  start_date: string | null;
  end_date: string | null;
  status: "ACTIVE" | "UPCOMING" | "COMPLETED";
  student_count?: number;
  trainers?: { id: number; full_name: string; email: string }[];
}

export interface StudentRecord {
  enrolment_id: number;
  student_id: number;
  full_name: string;
  email: string;
  phone: string | null;
  batch_id: number;
  batch_name: string;
  batch_code: string;
  status: string;
  enrolment_source: string;
  enrolled_at: string;
}

export interface EnrolmentLinkItem {
  id: number;
  programme_id: number;
  batch_id: number;
  batch_name: string;
  label: string | null;
  expires_at: string;
  is_revoked: boolean;
  max_uses: number | null;
  use_count: number;
  created_at: string;
}

export interface EnrolmentRequestItem {
  id: number;
  enrolment_link_id: number;
  programme_id: number;
  batch_id: number;
  batch_name: string;
  full_name: string;
  email: string;
  phone: string | null;
  qualification: string | null;
  notes: string | null;
  status: "PENDING" | "APPROVED" | "REJECTED";
  created_at: string;
}

export interface ClassSession {
  id: number;
  programme_id: number;
  batch_id: number;
  batch_name?: string;
  trainer_id: number;
  trainer_name?: string;
  topic: string;
  description: string | null;
  scheduled_start: string;
  scheduled_end: string;
  status: "SCHEDULED" | "COMPLETED" | "CANCELLED";
  is_upcoming?: boolean;
  attendance_counts?: {
    present: number;
    absent: number;
    pending_review: number;
  };
}

export interface AttendanceRecordItem {
  id: number;
  session_id: number;
  student_id: number;
  student_name: string;
  student_email: string;
  status: "PENDING_REVIEW" | "PRESENT" | "ABSENT";
  checked_in_at: string | null;
  reviewed_at: string | null;
  notes: string | null;
  correction_history: {
    previous_status: string;
    new_status: string;
    reason: string;
    created_at: string;
  }[];
}

export interface AssignmentItem {
  id: number;
  programme_id: number;
  batch_id: number;
  batch_name?: string;
  title: string;
  description: string;
  instructions: string | null;
  assignment_type: "BATCH" | "SELECTED_STUDENTS" | "GROUP";
  max_marks: number;
  deadline: string;
  allow_resubmission: boolean;
  attachments: { id: number; original_filename: string; size_bytes: number }[];
  groups: { id: number; name: string; members: { student_id: number; full_name: string }[] }[];
  dashboard: {
    total_assigned: number;
    submitted: number;
    not_submitted: number;
    under_review: number;
    evaluated: number;
    overdue: number;
  };
}

export interface SubmissionItem {
  id: number;
  assignment_id: number;
  assignment_title: string;
  max_marks: number;
  student_id: number;
  student_name: string;
  student_email: string;
  group_id: number | null;
  version_number: number;
  text_answer: string | null;
  status: "SUBMITTED" | "UNDER_REVIEW" | "EVALUATED";
  is_late: boolean;
  submitted_at: string;
  files: { id: number; original_filename: string; size_bytes: number }[];
  evaluation: {
    id: number;
    marks: number;
    feedback: string | null;
    status: "DRAFT" | "PUBLISHED";
    published_at: string | null;
  } | null;
}

export interface EvaluationItem {
  id: number;
  submission_id: number;
  assignment_id: number;
  assignment_title: string;
  assignment_type: string;
  max_marks: number;
  student_id: number;
  student_name: string;
  marks: number;
  feedback: string | null;
  status: "DRAFT" | "PUBLISHED";
  published_at: string | null;
  updated_at: string;
  revisions: {
    previous_marks: number | null;
    new_marks: number;
    previous_status: string | null;
    new_status: string;
    revision_reason: string;
    created_at: string;
  }[];
}

export interface ProjectItem {
  id: number;
  programme_id: number;
  batch_id: number;
  batch_name: string;
  title: string;
  description: string;
  project_type: "INDIVIDUAL" | "GROUP";
  status: "NOT_STARTED" | "IN_PROGRESS" | "REVIEW" | "COMPLETED";
  deadline: string | null;
  trainer_feedback: string | null;
  completion_percent: number;
  members: { student_id: number; full_name: string; role_label: string | null }[];
  milestones: {
    id: number;
    title: string;
    description: string | null;
    due_date: string | null;
    status: "PENDING" | "SUBMITTED" | "APPROVED" | "REVISION_REQUESTED";
    submission_notes: string | null;
    submitted_at: string | null;
    trainer_feedback: string | null;
    is_completed: boolean;
    order_index: number;
  }[];
  updates: {
    id: number;
    author_name: string;
    content: string;
    progress_percent: number;
    created_at: string;
  }[];
  files: {
    id: number;
    original_filename: string;
    size_bytes: number;
    created_at: string;
  }[];
}
