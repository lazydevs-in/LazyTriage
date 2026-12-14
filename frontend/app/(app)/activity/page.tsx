"use client";

import { useEffect, useState } from "react";
import { ActivityRow, type ActivityEvent, type ActivityPage } from "@/components/activity";
import { CHIP } from "@/components/issue-type";
import { Alert, Button, CARD, Loading, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";

const KINDS = [
    "triaged",
    "dry_run",
    "applied",
    "github_error",
    "reviewed",
    "settings_changed",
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

            <div role="group" aria-label="Filter by kind" className="flex flex-wrap gap-gutter-sm">
                {[null, ...KINDS].map((k) => {
                    const pressed = kind === k;
                    return (
                        <button
                            key={k ?? "all"}
                            type="button"
                            aria-pressed={pressed}
                            onClick={() => setKind(k)}
                            className={`${CHIP} transition-colors duration-150 ease-out ${pressed ? "bg-okre-refurbished text-on-okre-refurbished" : "bg-subtle text-ink hover:bg-hairline"
                                }`}
                        >
                            {k ? k.replaceAll("_", " ") : "all"}
                        </button>
                    );
                })}
            </div>

            {error && <Alert>{error}</Alert>}
            {!events && !error && <Loading label="Loading activity" />}

            {events && (
                <section className={CARD} aria-label="Events">
                    {events.length === 0 ? (
                        <p className="text-body-sm text-muted">No events{kind ? ` of kind ${kind.replaceAll("_", " ")}` : ""} yet.</p>
                    ) : (
                        <ul>
                            {events.map((e) => (
                                <ActivityRow key={e.id} event={e} />
                            ))}
                        </ul>
                    )}
                </section>
            )}

            {events && next !== null && (
                <Button kind="secondary" className="self-center" busy={loadingMore} onClick={loadOlder}>
                    Load older
                </Button>
            )}
        </>
    );
}