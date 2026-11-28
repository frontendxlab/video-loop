import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { AppShell } from "@/components/layout/app-shell";

vi.mock("@tanstack/react-router", () => ({
  Link: ({
    children,
    to,
    ...props
  }: {
    children: React.ReactNode;
    to?: string;
  }) => (
    <a href={to} {...props}>
      {children}
    </a>
  ),
}));

describe("AppShell", () => {
  it("renders the logo and app name", () => {
    render(
      <AppShell>
        <div data-testid="page-content">Page</div>
      </AppShell>,
    );
    expect(screen.getByText("VideoForge")).toBeInTheDocument();
    expect(screen.getByTestId("page-content")).toBeInTheDocument();
  });

  it("links to /create from the logo", () => {
    render(
      <AppShell>
        <div>Page</div>
      </AppShell>,
    );
    const logoLink = screen.getByText("VideoForge").closest("a");
    expect(logoLink).toHaveAttribute("href", "/create");
  });

  it("links to /jobs from the jobs icon button", () => {
    render(
      <AppShell>
        <div>Page</div>
      </AppShell>,
    );
    const jobsLink = screen.getByLabelText("Jobs").closest("a");
    expect(jobsLink).toHaveAttribute("href", "/jobs");
  });

  it("links to /settings from the settings icon button", () => {
    render(
      <AppShell>
        <div>Page</div>
      </AppShell>,
    );
    const settingsLink = screen.getByLabelText("Settings").closest("a");
    expect(settingsLink).toHaveAttribute("href", "/settings");
  });
});
