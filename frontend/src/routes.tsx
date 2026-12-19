import { createBrowserRouter } from "react-router-dom";
import { Layout } from "@/components/layout/Layout";
import { DashboardPage } from "@/pages/dashboard";
import { TicketsPage } from "@/pages/tickets";
import { TicketDetailPage } from "@/pages/ticket-detail";
import { NewTicketPage } from "@/pages/new-ticket";
import { CustomersPage } from "@/pages/customers";
import { TeamsPage } from "@/pages/teams";
import { OrganizationsPage } from "@/pages/organizations";
import { SettingsPage } from "@/pages/settings";
import { ProfilePage } from "@/pages/profile";
import { LoginPage } from "@/pages/auth/login";
import { RegisterPage } from "@/pages/auth/register";
import { ForgotPasswordPage } from "@/pages/auth/forgot-password";
import { ResetPasswordPage } from "@/pages/auth/reset-password";
import { PortalLayout } from "@/pages/portal/portal-layout";
import { PortalLogin } from "@/pages/portal/login";
import { PortalRegister } from "@/pages/portal/register";
import { PortalTickets } from "@/pages/portal/tickets";
import { PortalNewTicket } from "@/pages/portal/new-ticket";
import { PortalTicketDetail } from "@/pages/portal/ticket-detail";
import { RequireAuth } from "@/components/auth/RequireAuth";

export const router = createBrowserRouter([
  {
    path: "/",
    element: <RequireAuth><Layout /></RequireAuth>,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: "dashboard", element: <DashboardPage /> },
      { path: "tickets", element: <TicketsPage /> },
      { path: "tickets/new", element: <NewTicketPage /> },
      { path: "tickets/:ticketId", element: <TicketDetailPage /> },
      { path: "customers", element: <CustomersPage /> },
      { path: "teams", element: <TeamsPage /> },
      { path: "organizations", element: <OrganizationsPage /> },
      { path: "settings", element: <SettingsPage /> },
      { path: "profile", element: <ProfilePage /> },
    ],
  },
  { path: "login", element: <LoginPage /> },
  { path: "register", element: <RegisterPage /> },
  { path: "forgot-password", element: <ForgotPasswordPage /> },
  { path: "reset-password/:uid/:token", element: <ResetPasswordPage /> },
  {
    path: "portal",
    element: <PortalLayout />,
    children: [
      { index: true, element: <RequireAuth redirectTo="/portal/login"><PortalTickets /></RequireAuth> },
      { path: "login", element: <PortalLogin /> },
      { path: "register", element: <PortalRegister /> },
      { path: "tickets", element: <RequireAuth redirectTo="/portal/login"><PortalTickets /></RequireAuth> },
      { path: "tickets/new", element: <RequireAuth redirectTo="/portal/login"><PortalNewTicket /></RequireAuth> },
      { path: "tickets/:ticketId", element: <RequireAuth redirectTo="/portal/login"><PortalTicketDetail /></RequireAuth> },
    ],
  },
]);
