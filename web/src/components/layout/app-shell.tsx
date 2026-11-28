import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { Film, List, Settings } from "lucide-react";
import { Button } from "@/components/ui/button";

interface AppShellProps {
  children: ReactNode;
}

export function AppShell({ children }: AppShellProps) {
  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden">
      <header className="flex h-12 items-center gap-4 border-b bg-background px-4">
        <Link
          to="/create"
          className="flex items-center gap-2 text-sm font-medium text-foreground"
        >
          <Film className="h-5 w-5 text-primary" />
          <span className="hidden sm:inline">VideoForge</span>
        </Link>

        <div className="ml-auto flex items-center gap-1">
          <Button asChild variant="ghost" size="icon" aria-label="Jobs">
            <Link to="/jobs">
              <List className="h-5 w-5" />
            </Link>
          </Button>
          <Button asChild variant="ghost" size="icon" aria-label="Settings">
            <Link to="/settings">
              <Settings className="h-5 w-5" />
            </Link>
          </Button>
        </div>
      </header>

      <main className="flex-1 overflow-y-auto">{children}</main>
    </div>
  );
}
