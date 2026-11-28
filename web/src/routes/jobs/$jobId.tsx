import { useEffect, useState, useCallback } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { ArrowLeft, RefreshCw, Square, RotateCcw, Film, GitBranch, Download, Volume2 } from "lucide-react";
import { useSSE } from "@/hooks/useSSE";
import { JobStatusBadge } from "@/components/jobs/JobStatusBadge";
import { Progress } from "@/components/ui/progress";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Separator } from "@/components/ui/separator";
import { Badge } from "@/components/ui/badge";
import { StageTimeline } from "@/components/job-detail/StageTimeline";
import { EventLog } from "@/components/job-detail/EventLog";
import { SubagentCard } from "@/components/job-detail/SubagentCard";
import { SceneTable } from "@/components/job-detail/SceneTable";
import { FlowJobCanvas } from "@/components/flow-job-canvas";
import { fetchJob, stopJob, retryJob } from "@/lib/api";
import type { Job } from "@/types/job";

export const Route = createFileRoute("/jobs/$jobId")({
  component: JobDetailPage,
});

function JobDetailPage() {
  const { jobId } = Route.useParams();
  const [job, setJob] = useState<Job | null | undefined>(undefined);
  const [actionState, setActionState] = useState<string | null>(null);

  const loadJob = useCallback(async () => {
    const data = await fetchJob(jobId);
    setJob(data);
  }, [jobId]);

  useEffect(() => {
    setJob(undefined);
    loadJob();
  }, [loadJob]);

  const { events, connected } = useSSE(jobId, { enabled: job?.status === "running" });

  /* Refetch job detail whenever a new SSE event arrives so the UI stays in sync
     with the backend as the pipeline progresses. */
  useEffect(() => {
    if (events.length > 0) {
      loadJob();
    }
  }, [events.length, loadJob]);

  const handleStop = useCallback(async () => {
    setActionState("stopping");
    const res = await stopJob(jobId);
    setActionState(res ? "stopped" : "error");
    if (res) {
      loadJob();
      setTimeout(() => setActionState(null), 3000);
    }
  }, [jobId, loadJob]);

  const handleRetry = useCallback(async () => {
    setActionState("retrying");
    const res = await retryJob(jobId);
    setActionState(res ? "retried" : "error");
    if (res) {
      loadJob();
      setTimeout(() => setActionState(null), 3000);
    }
  }, [jobId, loadJob]);

  if (job === undefined) {
    return (
      <div className="mx-auto max-w-5xl py-16 text-center">
        <h2 className="text-xl font-bold">Loading job…</h2>
        <p className="mt-2 text-sm text-muted-foreground">Fetching details for "{jobId}".</p>
        <Link to="/jobs" className="mt-4 inline-flex items-center gap-1 text-sm text-primary hover:underline">
          <ArrowLeft className="h-4 w-4" /> Back to Jobs
        </Link>
      </div>
    );
  }

  if (job === null) {
    return (
      <div className="mx-auto max-w-5xl py-16 text-center">
        <h2 className="text-xl font-bold">Job not found</h2>
        <p className="mt-2 text-sm text-muted-foreground">No job with ID "{jobId}" exists.</p>
        <Link to="/jobs" className="mt-4 inline-flex items-center gap-1 text-sm text-primary hover:underline">
          <ArrowLeft className="h-4 w-4" /> Back to Jobs
        </Link>
      </div>
    );
  }

  const allEvents = [...job.events, ...events];

  const isRunning = job.status === "running";
  const isFailed = job.status === "failed";

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <Link to="/jobs" className="mb-3 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
          <ArrowLeft className="h-4 w-4" /> Back to Jobs
        </Link>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">{job.title}</h1>
            <p className="mt-1 text-sm text-muted-foreground">{job.id} · Created {new Date(job.createdAt).toLocaleString()}</p>
          </div>
          <div className="flex items-center gap-2">
            <JobStatusBadge status={job.status} />
            <Badge variant="outline">{job.stage}</Badge>
          </div>
        </div>
      </div>

      <Tabs defaultValue="detail">
        <TabsList>
          <TabsTrigger value="detail" className="flex items-center gap-1.5">
            <Film className="h-4 w-4" /> Detail
          </TabsTrigger>
          <TabsTrigger value="flow" className="flex items-center gap-1.5">
            <GitBranch className="h-4 w-4" /> Flow Canvas
          </TabsTrigger>
        </TabsList>

        <TabsContent value="detail" className="space-y-6">
          {job.status === "completed" && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-sm">
                  <Film className="h-4 w-4" /> Your video is ready
                </CardTitle>
                <CardDescription>Watch the final render or download the MP4.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                <video
                  controls
                  preload="metadata"
                  className="w-full max-h-[480px] rounded-md border bg-black"
                  src={`http://localhost:8000/api/jobs/${encodeURIComponent(jobId)}/video`}
                  data-testid="job-video-player"
                >
                  Your browser does not support embedded video playback.
                </video>
                <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
                  <a
                    href={`http://localhost:8000/api/jobs/${encodeURIComponent(jobId)}/video`}
                    download={`${jobId}.mp4`}
                    className="inline-flex items-center gap-1 rounded-md border px-3 py-1.5 text-sm hover:bg-accent"
                    data-testid="job-video-download"
                  >
                    <Download className="h-4 w-4" /> Download MP4
                  </a>
                  <span>{job.scenes.length} scene{job.scenes.length === 1 ? "" : "s"}</span>
                </div>
              </CardContent>
            </Card>
          )}

          {job.scenes.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-sm">
                  <Volume2 className="h-4 w-4" /> Narration (hear each scene)
                </CardTitle>
                <CardDescription>Generated audio per scene. Press play to listen.</CardDescription>
              </CardHeader>
              <CardContent>
                <ul className="space-y-3" data-testid="job-scene-audio-list">
                  {job.scenes.map((scene, idx) => (
                    <li
                      key={scene.id ?? `${jobId}-${idx}`}
                      className="flex flex-col gap-2 rounded-md border bg-secondary/20 p-3 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="flex items-center gap-3 text-sm">
                        <span className="font-mono text-xs text-muted-foreground">#{idx + 1}</span>
                        <span className="rounded bg-secondary px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wider">
                          {scene.kind}
                        </span>
                        <span className="text-xs text-muted-foreground truncate max-w-[260px]">
                          {scene.engine ? `rendered with ${scene.engine}` : ""}
                        </span>
                      </div>
                      <audio
                        controls
                        preload="none"
                        className="h-9 w-full sm:w-72"
                        src={`http://localhost:8000/api/jobs/${encodeURIComponent(jobId)}/audio/${idx}`}
                        data-testid={`job-scene-audio-${idx}`}
                      >
                        Your browser does not support audio playback.
                      </audio>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardContent className="p-4">
              <div className="flex items-center gap-4">
                <span className="text-sm font-medium">{job.progressPct}%</span>
                <Progress value={job.progressPct} className="flex-1" />
                {connected && (
                  <span className="flex items-center gap-1 text-xs text-emerald-500">
                    <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-500" /> SSE live
                  </span>
                )}
              </div>
              {job.error && <p className="mt-2 text-sm text-destructive">{job.error}</p>}
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-sm">Stage Timeline</CardTitle></CardHeader>
            <CardContent><StageTimeline job={job} /></CardContent>
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-sm">Event Log</CardTitle></CardHeader>
              <CardContent><EventLog events={allEvents} /></CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-sm">Subagents ({job.subagents.length})</CardTitle></CardHeader>
              <CardContent>
                {job.subagents.length === 0 ? (
                  <p className="py-4 text-sm text-muted-foreground italic">No subagents spawned yet.</p>
                ) : (
                  <div className="space-y-2">{job.subagents.map((sa) => <SubagentCard key={sa.id} subagent={sa} />)}</div>
                )}
              </CardContent>
            </Card>
          </div>

          <Separator />

          <Card>
            <CardHeader><CardTitle className="text-sm">Scenes</CardTitle></CardHeader>
            <CardContent><SceneTable scenes={job.scenes} jobId={jobId} /></CardContent>
          </Card>

          <div className="flex gap-3">
            <button onClick={() => window.location.reload()} className="inline-flex items-center gap-1 rounded-md border px-3 py-1.5 text-sm hover:bg-accent">
              <RefreshCw className="h-4 w-4" /> Refresh
            </button>

            {isRunning && (
              <button
                onClick={handleStop}
                disabled={actionState === "stopping"}
                className="inline-flex items-center gap-1 rounded-md border border-destructive/50 px-3 py-1.5 text-sm text-destructive hover:bg-destructive/10 disabled:opacity-50"
              >
                <Square className="h-4 w-4" />
                {actionState === "stopping" ? "Stopping..." : actionState === "stopped" ? "Stopped" : "Stop"}
              </button>
            )}

            {isFailed && (
              <button
                onClick={handleRetry}
                disabled={actionState === "retrying"}
                className="inline-flex items-center gap-1 rounded-md border border-amber-500/50 px-3 py-1.5 text-sm text-amber-500 hover:bg-amber-500/10 disabled:opacity-50"
              >
                <RotateCcw className="h-4 w-4" />
                {actionState === "retrying" ? "Retrying..." : actionState === "retried" ? "Retried" : "Retry"}
              </button>
            )}

            <span className="self-center text-xs text-muted-foreground">{allEvents.length} events captured</span>
          </div>
        </TabsContent>

        <TabsContent value="flow">
          <FlowJobCanvas job={job} sseEvents={events} className="h-[600px]" />
        </TabsContent>
      </Tabs>
    </div>
  );
}
