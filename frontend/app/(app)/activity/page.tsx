"use client";

import { useEffect, useState } from "react";
import { ActivityRow, type ActivityEvent, type ActivityPage } from "@/components/activity";
import { Alert, Button, Loading, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";

const KINDS = [
    "triaged",
    "dry_run",
    "applied",
    "reviewed",
    "settings_changed",
    "github_error",
    "labeled",
    "closed",
    "reopened",
    "edited",
    "skipped",
];
const PAGE = 50;

function url(kind: string | null, before: number | null) {
    const params = new URLSearchParams({ limit: String(PAGE) });
    if (kind) params.set("kind", kind);
    if (before) params.set("before_id", String(before));
    return `/api/activity?${params}`;
}

export default function ActivityPageView() {
    const [kind, setKind] = useState<string | null>(null);
    const [events, setEvents] = useState<ActivityEvent[] | null>(null);
    const [next, setNext] = useState<number | null>(null);
    const [loadingMore, setLoadingMore] = useState(false);
    const [error, setError] = useState<string | null>(null);

    // Reload the first page whenever the filter changes
    useEffect(() => {
        let current = true;
        setEvents(null);
        setError(null);
        api<ActivityPage>(url(kind, null))
            .then((page) => {
                if (!current) return;
                setEvents(page.events);
                setNext(page.next_before_id);
            })
            .catch((err: Error) => current && setError(err.message));
        return () => {
            current = false;
        };
    }, [kind]);

    async function loadOlder() {
        setLoadingMore(true);
        try {
            const page = await api<ActivityPage>(url(kind, next));
            setEvents((old) => [...(old ?? []), ...page.events]);
            setNext(page.next_before_id);
        } catch (err) {
            setError((err as Error).message);
        } finally {
            setLoadingMore(false);
        }
    }

    return (
        <>
            <PageTitle>Activity</PageTitle>

            <div role="group" aria-label="Filter by event kind" className="flex flex-wrap items-center gap-gutter-sm">
                {[null, ...KINDS].map((k) => {
                    const pressed = kind === k;
                    return (
                        <button
                            key={k ?? "all"}
                            type="button"
                            aria-pressed={pressed}
                            onClick={() => setKind(k)}
                            className={`inline-flex items-center rounded-full px-gutter-md py-gutter-xs font-label text-label-sm transition-colors duration-150 ease-out ${
                                pressed
                                    ? "bg-okre-refurbished text-on-okre-refurbished"
                                    : "border border-border-hairline bg-surface-lowest text-okre-dark-brown hover:bg-surface-subtle"
                            }`}
                        >
                            {k ?? "All"}
                        </button>
                    );
                })}
            </div>

            {error && <Alert>{error}</Alert>}
            {!events && !error && <Loading label="Loading activity" />}

            {events && (
                <section
                    aria-label="Activity feed"
                    className="rounded-surface border border-border-hairline bg-surface-lowest shadow-card"
                >
                    {events.length === 0 ? (
                        <p className="px-card-pad py-gutter-lg font-body text-body-sm text-text-muted">
                            No events{kind ? ` of kind ${kind}` : ""} yet.
                        </p>
                    ) : (
                        <ul className="divide-y divide-border-hairline">
                            {events.map((e) => (
                                <ActivityRow key={e.id} event={e} />
                            ))}
                        </ul>
                    )}
                </section>
            )}

            {events && next !== null && (
                <div className="flex justify-center">
                    <Button kind="secondary" busy={loadingMore} onClick={loadOlder}>
                        Load older
                    </Button>
                </div>
            )}
        </>
    );
}
