# Database Schema — Teknara Training Hub

All tables reside in PostgreSQL and are managed via Alembic (`backend/migrations/`).

## Core Entities
- **`users`**: `id`, `full_name`, `email` (unique), `phone`, `password_hash` (Argon2id), `role` (`HR_ADMIN`, `TRAINER`, `STUDENT`), `is_active`, `last_login_at`.
- **`user_sessions`**: `id`, `user_id`, `token_hash` (SHA-256, unique), `csrf_token`, `expires_at`, `revoked_at`.
- **`password_reset_tokens`**: `id`, `user_id`, `token_hash`, `expires_at`, `used_at`.

## Programme & Enrolment Isolation
- **`programmes`**: `id`, `slug` (unique), `name` (unique), `description`, `accent_color`, `is_active`.
- **`batches`**: `id`, `programme_id`, `name`, `code`, `start_date`, `end_date`, `status` (`ACTIVE`, `UPCOMING`, `COMPLETED`). Unique `(programme_id, code)`.
- **`trainer_batch_assignments`**: Maps `trainer_id` to `(programme_id, batch_id)`.
- **`student_enrolments`**: Maps `student_id` to `(programme_id, batch_id)` with `status` (`ACTIVE`, `DROPPED`, `COMPLETED`) and `enrolment_source` (`MANUAL`, `LINK`).
- **`enrolment_links`**: `programme_id`, `batch_id`, `token_hash`, `expires_at`, `is_revoked`, `max_uses`, `use_count`.
- **`enrolment_requests`**: Pending/approved/rejected student registrations bound to `enrolment_link_id`, `programme_id`, and `batch_id`.

## Sessions & Attendance
- **`class_sessions`**: `programme_id`, `batch_id`, `trainer_id`, `topic`, `description`, `scheduled_start`, `scheduled_end`, `status`.
- **`attendance_links`**: `session_id`, `token_hash`, `expires_at`, `is_revoked`.
- **`attendance_records`**: `session_id`, `programme_id`, `batch_id`, `student_id`, `status` (`PENDING_REVIEW`, `PRESENT`, `ABSENT`), `checked_in_at`, `reviewed_by_id`, `reviewed_at`. Unique `(session_id, student_id)`.
- **`attendance_correction_logs`**: Audit trail of manual attendance status changes and reasons.

## Assignments, Submissions & Evaluations
- **`assignments`**: `programme_id`, `batch_id`, `title`, `description`, `instructions`, `assignment_type` (`BATCH`, `SELECTED_STUDENTS`, `GROUP`), `max_marks`, `deadline`, `allow_resubmission`.
- **`assignment_attachments`**, **`assignment_targets`**, **`assignment_groups`**, **`assignment_group_members`** (snapshot at assignment creation).
- **`submissions`** & **`submission_files`**: Versioned (`version_number`) student submissions with `is_late` and private file metadata.
- **`evaluations`** & **`evaluation_revision_logs`**: `marks`, `feedback`, `status` (`DRAFT`, `PUBLISHED`), `published_at`, and revision reasons.

## Projects & System
- **`projects`**, **`project_members`**, **`project_milestones`**, **`project_updates`**, **`project_files`**.
- **`app_settings`** (SMTP & organization config) and **`audit_logs`**.
