import { describe, it, expect, vi, beforeEach } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "@/test/helpers";

const { apiMock } = vi.hoisted(() => ({
  apiMock: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
}));

vi.mock("@/lib/api", () => ({
  api: apiMock,
  default: apiMock,
  getToken: () => localStorage.getItem("resolve_token"),
  setToken: vi.fn(),
  clearAuth: vi.fn(),
  setLogoutHandler: vi.fn(),
}));

import { TeamsPage } from "./teams";

const team = {
  id: 1,
  name: "Technical Support",
  member_count: 2,
  open_ticket_count: 0,
};

const orgMembers = [
  { id: 1, user: { id: 3, full_name: "Alex Agent", email: "agent@demo.resolve.local" }, role: "agent" },
  { id: 2, user: { id: 4, full_name: "Blake Agent", email: "agent2@demo.resolve.local" }, role: "agent" },
];

const teamMembers = [
  { id: 10, user: { id: 3, full_name: "Alex Agent" }, role: "member" },
];

function mockApiForRole(userMembershipRole: string) {
  apiMock.get.mockImplementation((url: string) => {
    if (url === "/api/organizations/memberships/") {
      return Promise.resolve({
        data: { results: [{ id: 1, name: "Acme Inc", user_membership_role: userMembershipRole }] },
      });
    }
    if (url === "/api/organizations/1/teams/") {
      return Promise.resolve({ data: { results: [team] } });
    }
    if (url === "/api/organizations/1/memberships/") {
      return Promise.resolve({ data: { results: orgMembers } });
    }
    if (url === "/api/organizations/1/teams/1/members/") {
      return Promise.resolve({ data: { results: teamMembers } });
    }
    return Promise.reject(new Error(`Unexpected URL: ${url}`));
  });
}

describe("TeamsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it("shows team management controls to owners", async () => {
    mockApiForRole("owner");

    renderWithProviders(<TeamsPage />, { route: "/teams" });

    expect(await screen.findByText("Technical Support")).toBeInTheDocument();
    expect(await screen.findByPlaceholderText("New team name")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create team" })).toBeInTheDocument();
    // Team member fetched from the team members endpoint is rendered.
    expect(await screen.findByText("Alex Agent")).toBeInTheDocument();
  });

  it("hides team management controls from plain agents", async () => {
    mockApiForRole("agent");

    renderWithProviders(<TeamsPage />, { route: "/teams" });

    expect(await screen.findByText("Technical Support")).toBeInTheDocument();
    expect(screen.queryByPlaceholderText("New team name")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create team" })).not.toBeInTheDocument();
    // Read-only members still see the team roster.
    expect(await screen.findByText("Alex Agent")).toBeInTheDocument();
  });

  it("creates a team through the API when the form is submitted", async () => {
    mockApiForRole("owner");
    apiMock.post.mockResolvedValue({ data: { id: 2, name: "Escalations" } });

    const u = userEvent.setup();
    renderWithProviders(<TeamsPage />, { route: "/teams" });

    const input = await screen.findByPlaceholderText("New team name");
    await u.type(input, "Escalations");
    await u.click(screen.getByRole("button", { name: "Create team" }));

    await waitFor(() => {
      expect(apiMock.post).toHaveBeenCalledWith("/api/organizations/1/teams/", {
        name: "Escalations",
      });
    });
  });
});
