
"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ActivityRow, type ActivityPage } from "@/components/activity";
import { typeBar, typeLabel } from "@/components/issue-type";
import { Alert, BUTTON, BUTTON_BASE, CARD, Loading, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";

type Overview = {
    issues: number;
    open: number;
    needs_review: number;
    cleared_rate: number | null;
    by_type: Record<string, number>;
    corrections: number;
    github_errors: number;
    installed: number;
};

type SheetSyncResult = {
    rows: Record<string, number>;
    synced_at: string;
    sheet_url: string;
};

function Tile({ label, value, tone = "text-figure" }: { label: string; value: string; tone?: string }) {
    return (
        <div className={`${CARD} flex flex-col gap-gutter-xs`}>
            <span className="text-body-sm text-muted">{label}</span>
            <span className={`font-display text-display-lg-mobile tabular-nums md:text-display-lg ${tone}`}>{value}</span>
        </div>
    );
}

export default function OverviewPage() {
    const [data, setData] = useState<Overview | null>(null);
    const [recent, setRecent] = useState<ActivityPage | null>(null);
    const [error, setError] = useState<string | null>(null);

    const [syncing, setSyncing] = useState(false);
    const [syncResult, setSyncResult] = useState<SheetSyncResult | null>(null);
    const [syncError, setSyncError] = useState<string | null>(null);

    useEffect(() => {
        Promise.all([api<Overview>("/api/overview"), api<ActivityPage>("/api/activity?limit=5")])
            .then(([overview, activity]) => {
                setData(overview);
                setRecent(activity);
            })
            .catch((err: Error) => setError(err.message));
    }, []);

    async function handleSheetSync() {
        setSyncing(true);
        setSyncError(null);
        setSyncResult(null);

        try {
            const response = await fetch("/api/sheet-sync", {
                method: "POST",
                credentials: "include",
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.detail || "Google Sheets sync failed");
            }

            setSyncResult(result);
        } catch (err) {
            setSyncError(err instanceof Error ? err.message : "Google Sheets sync failed");
        } finally {
            setSyncing(false);
        }
    }

    const types = Object.entries(data?.by_type ?? {}).sort((a, b) => b[1] - a[1]);
    const total = types.reduce((sum, [, n]) => sum + n, 0) || 1;

    return (
        <>
            <div className="flex flex-wrap items-center justify-between gap-gutter-md">
                <PageTitle>Overview</PageTitle>

                <div className="flex flex-wrap gap-3">
                    <button
                        type="button"
                        onClick={handleSheetSync}
                        disabled={syncing}
                        className={`${BUTTON_BASE} ${BUTTON.secondary} disabled:cursor-not-allowed disabled:opacity-50`}
                    >
                        {syncing ? "Syncing..." : "Sync to Google Sheet"}
                    </button>

                    <a href="/api/report.xlsx" download className={`${BUTTON_BASE} ${BUTTON.secondary}`}>
                        <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4 text-accent">
                            <path d="M12 4v11m0 0-4-4m4 4 4-4M5 20h14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
                        </svg>
                        Download Excel report
                    </a>
                </div>
            </div>

            {error && <Alert>{error}</Alert>}
            {syncError && <Alert>{syncError}</Alert>}

            {syncResult && (
                <div className={`${CARD} flex flex-wrap items-center justify-between gap-3`}>
                    <div>
                        <p className="font-semibold text-green-700">
                            Google Sheets synced successfully!
                        </p>
                        <p className="text-body-sm text-muted">
                            Last synced: {new Date(syncResult.synced_at).toLocaleString()}
                        </p>
                        <p className="text-body-sm text-muted">
                            Summary: {syncResult.rows.Summary ?? 0} | Issues: {syncResult.rows.Issues ?? 0} | Feedback: {syncResult.rows.Feedback ?? 0}
                        </p>
                    </div>

                    <a
                        href={syncResult.sheet_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-accent hover:underline"
                    >
                        Open Google Sheet →
                    </a>
                </div>
            )}

            {!data && !error && <Loading label="Loading overview" />}

            {data && data.installed === 0 && (
                <section className={CARD}>
                    <p className="text-body-md">No repositories installed for this account. <Link href="/install" className="text-accent underline-offset-2 hover:underline">Pick one to install.</Link></p>
                </section>
            )}

            {data && (
                <>
                    <section aria-label="Totals" className="grid grid-cols-2 gap-gutter-lg md:grid-cols-3 xl:grid-cols-6">
                        <Tile label="Issues triaged" value={String(data.issues)} />
                        <Tile label="Open" value={String(data.open)} />
                        <Link
                            href="/review"
                            className="flex flex-col gap-gutter-xs rounded-surface bg-okre-coral p-card-pad text-on-okre-coral shadow-card transition-colors duration-150 ease-out hover:bg-okre-coral/90"
                        >
                            <span className="text-body-sm">Needs review</span>
                            <span className="font-display text-display-lg-mobile tabular-nums md:text-display-lg">
                                {data.needs_review}
                            </span>
                        </Link>
                        <Tile
                            label="Cleared automatically"
                            value={data.cleared_rate === null ? "–" : `${Math.round(data.cleared_rate * 100)}%`}
                        />
                        <Tile label="Corrections" value={String(data.corrections)} tone="text-figure-alt" />
                        <Tile label="GitHub errors" value={String(data.github_errors)} />
                    </section>

                    <div className="grid gap-section-gap lg:grid-cols-2">
                        <section className={CARD} aria-labelledby="by-type">
                            <h2 id="by-type" className="mb-gutter-lg text-headline-md">
                                Issues by type
                            </h2>
                            {types.length === 0 ? (
                                <p className="text-body-sm text-muted">No issues triaged yet.</p>
                            ) : (
                                <ul className="flex flex-col gap-gutter-md">
                                    {types.map(([type, count]) => (
                                        <li key={type} className="grid grid-cols-[8rem_1fr_3rem] items-center gap-gutter-md">
                                            <span className="text-body-sm">{typeLabel(type)}</span>
                                            <span className="h-2 rounded-full bg-subtle">
                                                <span
                                                    className={`block h-2 rounded-full ${typeBar(type)}`}
                                                    style={{ width: `${(count / total) * 100}%` }}
                                                />
                                            </span>
                                            <span className="text-right font-mono text-mono-md tabular-nums">{count}</span>
                                        </li>
                                    ))}
                                </ul>
                            )}
                        </section>

                        <section className={CARD} aria-labelledby="recent">
                            <div className="mb-gutter-sm flex items-center justify-between">
                                <h2 id="recent" className="text-headline-md">
                                    Recent activity
                                </h2>
                                <Link href="/activity" className="rounded-control text-label-lg text-accent hover:underline">
                                    View all
                                </Link>
                            </div>
                            {recent && recent.events.length > 0 ? (
                                <ul>
                                    {recent.events.map((event) => (
                                        <ActivityRow key={event.id} event={event} />
                                    ))}
                                </ul>
                            ) : (
                                <p className="text-body-sm text-muted">Nothing yet. Events appear when lazybot sees issues.</p>
                            )}
                        </section>
                    </div>
                </>
            )}
        </>
    );
}
