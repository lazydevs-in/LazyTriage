"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { type ActivityEvent, type ActivityPage } from "@/components/activity";
import { DownloadIcon, SyncIcon } from "@/components/icons";
import { Alert, BUTTON, BUTTON_BASE, CARD, Loading, Spinner } from "@/components/ui";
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
    sheet_url: string | null;
    errors?: string[];
};

const CATEGORIES = [
    { key: "bug", label: "Bug", color: "var(--color-okre-coral)" },
    { key: "feature_request", label: "Feature Request", color: "var(--color-okre-refurbished)" },
    { key: "question", label: "Question", color: "var(--color-okre-hospitality)" },
    { key: "docs", label: "Documentation", color: "var(--color-okre-blue)" },
] as const;

function categoryKey(raw: string): (typeof CATEGORIES)[number]["key"] | null {
    const name = raw.toLowerCase().replace(/^lazybot:/, "").replaceAll("-", "_");
    if (name === "bug") return "bug";
    if (name === "feature_request" || name === "feature") return "feature_request";
    if (name === "question") return "question";
    if (name === "docs" || name === "doc" || name === "documentation") return "docs";
    return null;
}

function categoryCounts(byType: Record<string, number>) {
    const counts = { bug: 0, feature_request: 0, question: 0, docs: 0 };
    for (const [raw, count] of Object.entries(byType)) {
        const key = categoryKey(raw);
        if (key) counts[key] += count;
    }
    return CATEGORIES.map((category) => ({ ...category, count: counts[category.key] }));
}

function startOfDay(date: Date) {
    const day = new Date(date);
    day.setHours(0, 0, 0, 0);
    return day;
}

function trendPoints(events: ActivityEvent[], complete: boolean) {
    const today = startOfDay(new Date());
    const days = Array.from({ length: 7 }, (_, index) => {
        const start = new Date(today);
        start.setDate(today.getDate() - (6 - index));
        return start;
    });
    let visible = days;
    if (!complete) {
        if (events.length === 0) return [];
        const oldest = events.reduce((min, event) => Math.min(min, new Date(event.created_at).getTime()), Infinity);
        const afterPartial = startOfDay(new Date(oldest));
        afterPartial.setDate(afterPartial.getDate() + 1);
        visible = days.filter((day) => day >= afterPartial);
    }
    return visible.map((start) => {
        const end = new Date(start);
        end.setDate(start.getDate() + 1);
        const count = events.filter((event) => {
            if (event.kind !== "triaged") return false;
            const at = new Date(event.created_at);
            return at >= start && at < end;
        }).length;
        return {
            label: start.toLocaleDateString(undefined, { month: "short", day: "numeric" }),
            count,
        };
    });
}

function Tile({
    label,
    value,
    tone = "text-okre-dark-brown",
    href,
}: {
    label: string;
    value: string;
    tone?: string;
    href?: string;
}) {
    const body = (
        <>
            <span className="font-label text-label-sm text-text-muted">{label}</span>
            <span className={`font-display text-headline-lg tabular-nums ${tone}`}>{value}</span>
        </>
    );
    const className = `${CARD} flex h-full min-w-0 flex-col justify-between gap-gutter-sm p-gutter-lg`;
    if (href) {
        return (
            <Link href={href} className={`${className} transition-colors duration-150 ease-out hover:bg-surface-subtle`}>
                {body}
            </Link>
        );
    }
    return <div className={className}>{body}</div>;
}

function Donut({ slices }: { slices: { color: string; count: number; label: string }[] }) {
    const total = slices.reduce((sum, slice) => sum + slice.count, 0);
    const radius = 42;
    const circumference = 2 * Math.PI * radius;
    const drawn = slices.filter((slice) => slice.count > 0);
    const gap = drawn.length > 1 ? 3 : 0;
    let offset = 0;

    return (
        <svg viewBox="0 0 120 120" className="h-36 w-36 shrink-0" role="img" aria-label="Issues by type">
            <circle cx="60" cy="60" r={radius} fill="none" stroke="var(--color-border-hairline)" strokeWidth="14" />
            {total > 0 &&
                drawn.map((slice) => {
                    const length = Math.max((slice.count / total) * circumference - gap, 1);
                    const dash = `${length} ${circumference - length}`;
                    const circle = (
                        <circle
                            key={slice.label}
                            cx="60"
                            cy="60"
                            r={radius}
                            fill="none"
                            stroke={slice.color}
                            strokeWidth="14"
                            strokeDasharray={dash}
                            strokeDashoffset={-offset}
                            transform="rotate(-90 60 60)"
                        />
                    );
                    offset += (slice.count / total) * circumference;
                    return circle;
                })}
            <text x="60" y="56" textAnchor="middle" className="fill-okre-dark-brown font-display text-[18px]">
                {total}
            </text>
            <text x="60" y="72" textAnchor="middle" className="fill-text-muted font-label text-[8px]">
                issues
            </text>
        </svg>
    );
}

function Trend({ points }: { points: { label: string; count: number }[] }) {
    if (points.length === 0) {
        return <p className="font-body text-body-sm text-text-muted">No complete triage days to chart yet.</p>;
    }
    const max = Math.max(1, ...points.map((point) => point.count));
    const width = 280;
    const height = 88;
    const coords = points.map((point, index) => {
        const x = points.length === 1 ? width / 2 : (index / (points.length - 1)) * width;
        const y = height - (point.count / max) * (height - 8) - 4;
        return { x, y, ...point };
    });
    const line = coords.map((point) => `${point.x},${point.y}`).join(" ");

    return (
        <figure className="flex flex-col gap-gutter-sm">
            <svg viewBox={`0 0 ${width} ${height}`} className="h-28 w-full" role="img" aria-label="Issues triaged over the last 7 days">
                <polyline fill="none" stroke="var(--color-okre-refurbished)" strokeWidth="2.5" points={line} />
                {coords.map((point) => (
                    <circle key={point.label} cx={point.x} cy={point.y} r="3.5" fill="var(--color-okre-refurbished)">
                        <title>{`${point.label}: ${point.count}`}</title>
                    </circle>
                ))}
            </svg>
            <div className="grid" style={{ gridTemplateColumns: `repeat(${points.length}, minmax(0, 1fr))` }}>
                {coords.map((point) => (
                    <span key={point.label} className="text-center font-label text-[11px] leading-4 text-text-muted">
                        {point.label}
                    </span>
                ))}
            </div>
        </figure>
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
        Promise.all([api<Overview>("/api/overview"), api<ActivityPage>("/api/activity?limit=200")])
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

    const slices = categoryCounts(data?.by_type ?? {});
    const sliceTotal = slices.reduce((sum, slice) => sum + slice.count, 0);
    const trend = trendPoints(recent?.events ?? [], recent?.next_before_id == null);
    const activityRows = recent?.events.slice(0, 6) ?? [];

    return (
        <>
            <div className="flex flex-col gap-gutter-md lg:flex-row lg:items-center lg:justify-between">
                <div className="flex min-w-0 flex-col gap-gutter-xs">
                    <h1 className="font-headline text-headline-lg text-okre-dark-brown">Overview</h1>
                    <p className="font-body text-body-sm text-text-muted">
                        Monitor your repositories and issue triage at a glance.
                    </p>
                </div>

                <div className="flex flex-col gap-gutter-sm sm:flex-row sm:flex-wrap sm:items-center">
                    <button
                        type="button"
                        onClick={handleSheetSync}
                        disabled={syncing}
                        className={`${BUTTON_BASE} ${BUTTON.secondary} disabled:cursor-not-allowed disabled:opacity-60`}
                    >
                        {syncing ? <Spinner className="h-4 w-4 text-okre-refurbished" /> : <SyncIcon className="h-4 w-4 text-okre-refurbished" />}
                        {syncing ? "Syncing" : "Sync to Google Sheet"}
                    </button>

                    <a href="/api/report.xlsx" download className={`${BUTTON_BASE} ${BUTTON.secondary}`}>
                        <DownloadIcon className="h-4 w-4 text-okre-refurbished" />
                        Download Excel report
                    </a>
                </div>
            </div>

            {error && <Alert>{error}</Alert>}
            {syncError && <Alert>{syncError}</Alert>}

            {syncResult && (
                <div role="status" className={`${CARD} flex flex-wrap items-center justify-between gap-gutter-lg`}>
                    <div className="flex flex-col gap-gutter-xs">
                        <p className="font-title text-title-md text-okre-refurbished">Google Sheet synced</p>
                        <p className="font-body text-body-sm text-text-muted">
                            Last synced {new Date(syncResult.synced_at).toLocaleString()}
                        </p>
                        <p className="font-mono text-mono-md tabular-nums text-okre-dark-brown">
                            Summary {syncResult.rows.Summary ?? 0} · Issues {syncResult.rows.Issues ?? 0} · Feedback{" "}
                            {syncResult.rows.Feedback ?? 0}
                        </p>
                    </div>

                    {syncResult.sheet_url && (
                        <a
                            href={syncResult.sheet_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className={`${BUTTON_BASE} ${BUTTON.secondary}`}
                        >
                            Open Google Sheet
                        </a>
                    )}
                    {syncResult.errors && syncResult.errors.length > 0 && (
                        <div className="basis-full">
                            <Alert>{syncResult.errors.join(" ")}</Alert>
                        </div>
                    )}
                </div>
            )}

            {!data && !error && <Loading label="Loading overview" />}

            {data && data.installed === 0 && (
                <section className={CARD} aria-label="No repositories connected">
                    <p className="font-body text-body-md text-okre-dark-brown">
                        No repositories installed for this account.{" "}
                        <Link
                            href="/install"
                            className="rounded-control font-label text-label-lg text-okre-refurbished underline-offset-2 hover:text-okre-dark-brown hover:underline"
                        >
                            Pick one to install.
                        </Link>
                    </p>
                </section>
            )}

            {data && (
                <>
                    <section aria-label="Summary metrics" className="grid grid-cols-2 gap-gutter-md md:grid-cols-3 lg:grid-cols-6">
                        <Tile label="Issues triaged" value={String(data.issues)} tone="text-okre-refurbished" />
                        <Tile label="Open" value={String(data.open)} />
                        <Tile label="Needs review" value={String(data.needs_review)} tone="text-okre-coral" href="/review" />
                        <Tile
                            label="Cleared automatically"
                            value={data.cleared_rate === null ? "–" : `${Math.round(data.cleared_rate * 100)}%`}
                            tone="text-okre-refurbished"
                        />
                        <Tile label="Corrections" value={String(data.corrections)} tone="text-okre-blue" />
                        <Tile label="GitHub errors" value={String(data.github_errors)} tone="text-okre-coral" />
                    </section>

                    <div className="grid items-start gap-gutter-lg lg:grid-cols-2 lg:gap-section-gap">
                        <div className="flex flex-col gap-gutter-lg">
                            <section className={`${CARD} flex flex-col gap-gutter-lg`} aria-labelledby="by-type">
                                <h2 id="by-type" className="font-headline text-headline-md text-okre-dark-brown">
                                    Issues by Type
                                </h2>
                                <div className="flex flex-col items-center gap-gutter-lg sm:flex-row sm:items-center">
                                    <Donut slices={slices} />
                                    <ul className="grid w-full gap-gutter-sm">
                                        {slices.map((slice) => {
                                            const percent = sliceTotal === 0 ? 0 : Math.round((slice.count / sliceTotal) * 100);
                                            return (
                                                <li key={slice.key} className="grid grid-cols-[auto_1fr_auto_auto] items-center gap-gutter-md">
                                                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: slice.color }} />
                                                    <span className="font-body text-body-sm text-okre-dark-brown">{slice.label}</span>
                                                    <span className="font-mono text-mono-md tabular-nums text-okre-dark-brown">{slice.count}</span>
                                                    <span className="w-10 text-right font-label text-label-sm text-text-muted">{percent}%</span>
                                                </li>
                                            );
                                        })}
                                    </ul>
                                </div>
                            </section>

                            <section className={`${CARD} flex flex-col gap-gutter-md`} aria-labelledby="trend">
                                <h2 id="trend" className="font-headline text-headline-md text-okre-dark-brown">
                                    Triage Trend
                                </h2>
                                <Trend points={trend} />
                            </section>
                        </div>

                        <section className={`${CARD} flex flex-col gap-gutter-md`} aria-labelledby="recent">
                            <div className="flex items-center justify-between gap-gutter-md">
                                <h2 id="recent" className="font-headline text-headline-md text-okre-dark-brown">
                                    Recent Activity
                                </h2>
                                <Link
                                    href="/activity"
                                    className="rounded-control px-gutter-xs py-gutter-xs font-label text-label-sm text-okre-refurbished hover:text-okre-dark-brown"
                                >
                                    View all
                                </Link>
                            </div>
                            {activityRows.length > 0 ? (
                                <div className="overflow-x-auto">
                                    <table className="w-full min-w-[28rem] border-collapse text-left">
                                        <thead>
                                            <tr className="border-b border-border-hairline">
                                                {["Repo", "Issue", "Action", "Time"].map((heading) => (
                                                    <th key={heading} scope="col" className="py-gutter-sm pr-gutter-md font-label text-label-sm text-text-muted">
                                                        {heading}
                                                    </th>
                                                ))}
                                            </tr>
                                        </thead>
                                        <tbody>
                                            {activityRows.map((event) => (
                                                <tr key={event.id} className="border-b border-border-hairline last:border-0">
                                                    <td className="max-w-[10rem] truncate py-gutter-sm pr-gutter-md font-mono text-mono-md text-okre-dark-brown">
                                                        {event.repo}
                                                    </td>
                                                    <td className="py-gutter-sm pr-gutter-md font-mono text-mono-md tabular-nums text-okre-dark-brown">
                                                        {event.issue_number === null ? (
                                                            "–"
                                                        ) : (
                                                            <a
                                                                href={`https://github.com/${event.repo}/issues/${event.issue_number}`}
                                                                target="_blank"
                                                                rel="noreferrer"
                                                                className="rounded-control underline-offset-2 hover:underline"
                                                            >
                                                                #{event.issue_number}
                                                            </a>
                                                        )}
                                                    </td>
                                                    <td className="py-gutter-sm pr-gutter-md font-body text-body-sm text-okre-dark-brown">
                                                        {event.kind.replaceAll("_", " ")}
                                                    </td>
                                                    <td className="whitespace-nowrap py-gutter-sm font-mono text-mono-md tabular-nums text-text-muted">
                                                        <time dateTime={event.created_at}>
                                                            {new Date(event.created_at).toLocaleString(undefined, {
                                                                month: "short",
                                                                day: "numeric",
                                                                hour: "numeric",
                                                                minute: "2-digit",
                                                            })}
                                                        </time>
                                                    </td>
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                            ) : (
                                <p className="font-body text-body-sm text-text-muted">
                                    Nothing yet. Events appear when lazybot sees issues.
                                </p>
                            )}
                        </section>
                    </div>
                </>
            )}
        </>
    );
}
