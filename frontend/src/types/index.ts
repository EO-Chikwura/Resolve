export type Role =
  | "platform_admin"
  | "owner"
  | "manager"
  | "agent"
  | "customer"
  | "member";

export type TicketStatus = "new" | "open" | "pending" | "resolved" | "closed";
export type TicketPriority = "low" | "normal" | "high" | "urgent";
export type MessageType = "public" | "internal";

export interface User {
  id: number;
  email: string;
  full_name: string;
  is_platform_admin: boolean;
  is_active: boolean;
  date_joined: string;
  organization_ids: number[];
}

export interface Organization {
  id: number;
  name: string;
  slug: string;
  email: string;
  phone: string;
  address: string;
  website: string;
  settings: Record<string, unknown>;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  owner: number | null;
  member_count: number;
  user_membership_role: Role | null;
}

export interface OrganizationMember {
  id: number;
  user: User;
  role: Role;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  invited_by: number | null;
}

export interface Team {
  id: number;
  organization: number;
  name: string;
  slug: string;
  description: string;
  manager: number | null;
  manager_name: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  member_count: number;
  open_ticket_count: number;
}

export interface TeamMember {
  id: number;
  team: number;
  user: User;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface Customer {
  id: number;
  organization: number;
  user: number | null;
  name: string;
  email: string;
  phone: string;
  company: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  ticket_count: number;
  open_ticket_count: number;
}

export interface TicketCategory {
  id: number;
  organization: number;
  name: string;
  slug: string;
  description: string;
  color: string;
  is_active: boolean;
  created_at: string;
}

export interface Ticket {
  id: number;
  reference: string;
  subject: string;
  description: string;
  status: TicketStatus;
  priority: TicketPriority;
  category: TicketCategory | null;
  category_id: number | null;
  customer: Customer | null;
  customer_id: number;
  organization: number;
  team: Team | null;
  team_id: number | null;
  assigned_agent: User | null;
  assigned_agent_id: number | null;
  requested_by: number | null;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  closed_at: string | null;
  resolution_time: number | null;
}

export interface Message {
  id: number;
  ticket: number;
  author: User | null;
  customer: Customer | null;
  body: string;
  message_type: MessageType;
  is_internal: boolean;
  is_edited: boolean;
  attachments: Attachment[];
  created_at: string;
  updated_at: string;
}

export interface Attachment {
  id: number;
  message: number;
  ticket: number;
  file: string;
  file_url: string;
  filename: string;
  content_type: string;
  size: number;
  uploaded_by: number | null;
  created_at: string;
}

export interface Notification {
  id: number;
  organization: number;
  ticket: number | null;
  notification_type: string;
  title: string;
  message: string;
  link: string;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface AuditLog {
  id: number;
  actor: number | null;
  actor_email: string | null;
  organization: number | null;
  action: string;
  object_type: string;
  object_id: number;
  object_repr: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface AuthResponse {
  token: string;
  user: User;
}

export interface DashboardStats {
  total_tickets: number;
  open_tickets: number;
  pending_tickets: number;
  resolved_tickets: number;
  closed_tickets: number;
  unassigned_tickets: number;
  average_resolution_time: number | null;
  tickets_by_status: Record<string, number>;
  tickets_by_priority: Record<string, number>;
  tickets_over_time: Array<{ date: string; count: number }>;
  team_workload: Array<{
    team: string;
    open: number;
    total: number;
  }>;
}
