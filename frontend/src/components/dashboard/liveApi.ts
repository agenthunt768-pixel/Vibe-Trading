// Unusual Whales fork: client for the on-demand Dashboard refresh API.
import { ApiError, request } from "@/lib/api";
import type { SectorSnapshot } from "./types";

export interface DashboardSnapshot {
  asOf: string; // e.g. "2026-12-07 18:55 SGT"
  asOfDate: string; // US session date the trades are from
  generatedAt: string;
  sectors: SectorSnapshot[];
  failedSectors: string[];
}

export interface RefreshStep {
  label: string;
  status: "running" | "done" | "failed";
  detail: string;
  started_at: number;
  ended_at: number | null;
}

export interface RefreshRun {
  id: string | null;
  status: "idle" | "running" | "done" | "partial" | "failed";
  started_at?: number;
  finished_at?: number | null;
  error?: string | null;
  steps: RefreshStep[];
}

export const dashboardApi = {
  async snapshot(signal?: AbortSignal): Promise<DashboardSnapshot | null> {
    try {
      return await request<DashboardSnapshot>("/api/uw-dashboard/snapshot", { signal });
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return null;
      throw error;
    }
  },
  startRefresh: () => request<RefreshRun>("/api/uw-dashboard/refresh", { method: "POST" }),
  refreshStatus: (signal?: AbortSignal) => request<RefreshRun>("/api/uw-dashboard/refresh", { signal }),
};
