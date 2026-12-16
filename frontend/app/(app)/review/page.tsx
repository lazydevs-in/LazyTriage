"use client";

import { useEffect, useState } from "react";
import { ExternalIcon } from "@/components/icons";
import { CHIP, TypeChip, typeLabel } from "@/components/issue-type";
import { Alert, BUTTON_SMALL, Button, CARD, Loading, PageTitle, SELECT } from "@/components/ui";
import { api, ApiError, repoPath } from "@/lib/api";

type ReviewItem = {
    repo: string;
    number: number;
    title: string;
    type: string | null;
    type_conf: number | null;
    severity: string | null;
    team: string | null;
    url: string;
};

type ModelsInfo = { loaded: { task: string; classes: string[] }[] };

// choice = the type picked in the dropdown ("" means: keep the model's prediction)
type RowState = { choice: string; saving: boolean; done?: { type: string; changed: boolean }; error?: string };

const key = (item: ReviewItem) => `${item.repo}#${item.number}`;

function Confidence({ value }: { value: number | null }) {
    if (value === null) return <span className="font-mono text-mono-md text-text-muted">–</span>;
    return (
        <span className="inline-flex items-center gap-gutter-sm">
            <span className="h-1.5 w-14 overflow-hidden rounded-full bg-surface-subtle" aria-hidden="true">
                <span className="block h-full rounded-full bg-okre-refurbished" style={{ width: `${value * 100}%` }} />
            </span>
            <span className="font-mono text-mono-md tabular-nums text-okre-dark-brown">{value.toFixed(2)}</span>
        </span>
    );
}

export default function ReviewPage() {
    const [items, setItems] = useState<ReviewItem[] | null>(null);
    const [classes, setClasses] = useState<string[]>([]);
    const [rows, setRows] = useState<Record<string, RowState>>({});
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        // shortcut: shows the 100 least confident issues; add paging if the queue grows past that
        Promise.all([api<ReviewItem[]>("/api/review?limit=100"), api<ModelsInfo>("/api/models")])
            .then(([queue, models]) => {
                setItems(queue);
                setClasses(models.loaded.find((m) => m.task === "type")?.classes ?? []);
                setRows(Object.fromEntries(queue.map((i) => [key(i), { choice: "", saving: false }])));
            })
            .catch((err: Error) => setError(err.message));
    }, []);

    function update(k: string, patch: Partial<RowState>) {
        setRows((current) => ({ ...current, [k]: { ...current[k], ...patch } }));
    }

    // The type that will be saved: the dropdown choice, or the model's own prediction
    function chosenType(item: ReviewItem): string {
        return rows[key(item)]?.choice || item.type || "";
    }

    async function confirm(item: ReviewItem) {
        const k = key(item);
        update(k, { saving: true, error: undefined });
        try {
            const saved = await api<{ type: string; changed: boolean }>(
                `/api/issues/${repoPath(item.repo)}/${item.number}/review`,
                { method: "POST", body: JSON.stringify({ type: chosenType(item) }) },
            );
            update(k, { saving: false, done: { type: saved.type, changed: saved.changed } });
        } catch (err) {
            const message =
                err instanceof ApiError && err.status === 409
                    ? "Already reviewed (maybe on GitHub). Reload to refresh the queue."
                    : (err as Error).message;
            update(k, { saving: false, error: message });
        }
    }

    const waiting = items?.filter((i) => !rows[key(i)]?.done).length ?? 0;

    // The three controls on every row: open on GitHub, change type, confirm
    function actions(item: ReviewItem) {
        const k = key(item);
        const row = rows[k];
        if (!row) return null;

        if (row.done) {
            return (
                <span role="status" className={`${CHIP} bg-refurbished-tint text-on-refurbished-tint`}>
                    {row.done.changed ? `Changed to ${typeLabel(row.done.type)}` : "Confirmed"}
                </span>
            );
        }

        return (
            <div className="flex flex-col gap-gutter-xs">
                <div className="flex flex-wrap items-center gap-gutter-sm md:flex-nowrap md:justify-end">
                    <a
                        href={item.url}
                        target="_blank"
                        rel="noreferrer"
                        aria-label={`Open ${item.repo} #${item.number} on GitHub (opens in a new tab)`}
                        title="Open on GitHub"
                        className="hidden items-center justify-center rounded-control p-gutter-sm text-text-muted transition-colors duration-150 ease-out hover:bg-surface-subtle hover:text-okre-dark-brown md:inline-flex"
                    >
                        <ExternalIcon />
                    </a>

                    <select
                        aria-label={`Change type for ${item.repo} #${item.number}`}
                        value={row.choice}
                        disabled={row.saving}
                        onChange={(e) => update(k, { choice: e.target.value, error: undefined })}
                        className={`${SELECT} min-w-0 flex-1 md:flex-none`}
                    >
                        <option value="" disabled>
                            Change type
                        </option>
                        {classes.map((c) => (
                            <option key={c} value={c}>
                                {typeLabel(c)}
                            </option>
                        ))}
                    </select>

                    <Button
                        busy={row.saving}
                        disabled={!chosenType(item)}
                        onClick={() => confirm(item)}
                        className={`${BUTTON_SMALL} min-w-[5.5rem] flex-1 md:flex-none`}
                    >
                        {row.saving ? "Saving" : "Confirm"}
                    </Button>
                </div>
                {row.error && (
                    <div className="max-w-xs whitespace-normal text-left md:ml-auto">
                        <Alert>{row.error}</Alert>
                    </div>
                )}
            </div>
        );
    }

    const rowTone = (item: ReviewItem) => {
        const row = rows[key(item)];
        if (row?.done) return "bg-surface-subtle/60";
        if (row?.saving) return "bg-surface-subtle/40";
        return "transition-colors duration-150 ease-out hover:bg-surface-subtle/50";
    };

    return (
        <>
            <div className="flex flex-wrap items-center gap-gutter-md">
                <PageTitle>Review</PageTitle>
                {items && (
                    <span className={`${CHIP} bg-okre-coral tabular-nums text-on-okre-coral`}>{waiting} waiting</span>
                )}
            </div>

            {error && <Alert>{error}</Alert>}
            {!items && !error && <Loading label="Loading review queue" />}

            {items && items.length === 0 && (
                <section aria-label="Empty queue" className={CARD}>
                    <p className="font-body text-body-md text-okre-dark-brown">
                        All caught up. lazybot is confident about everything open.
                    </p>
                </section>
            )}

            {items && items.length > 0 && (
                <>
                    {/* ---------- desktop: table ---------- */}
                    <section
                        aria-label="Review queue"
                        className="hidden overflow-x-auto rounded-surface border border-border-hairline bg-surface-lowest shadow-card md:block"
                    >
                        <table className="w-full border-collapse text-left">
                            <thead>
                                <tr className="border-b border-border-hairline bg-surface-subtle">
                                    <th scope="col" className="whitespace-nowrap px-gutter-lg py-gutter-md font-label text-label-sm text-text-muted">Issue</th>
                                    <th scope="col" className="px-gutter-lg py-gutter-md font-label text-label-sm text-text-muted">Title</th>
                                    <th scope="col" className="whitespace-nowrap px-gutter-lg py-gutter-md font-label text-label-sm text-text-muted">Repository</th>
                                    <th scope="col" className="whitespace-nowrap px-gutter-lg py-gutter-md font-label text-label-sm text-text-muted">Predicted</th>
                                    <th scope="col" className="whitespace-nowrap px-gutter-lg py-gutter-md text-right font-label text-label-sm text-text-muted">Confidence</th>
                                    <th scope="col" className="whitespace-nowrap px-gutter-lg py-gutter-md text-right font-label text-label-sm text-text-muted">Actions</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-border-hairline">
                                {items.map((item) => {
                                    const done = !!rows[key(item)]?.done;
                                    return (
                                        <tr key={key(item)} className={rowTone(item)}>
                                            <td className="whitespace-nowrap px-gutter-lg py-gutter-lg align-top font-mono text-mono-md tabular-nums text-text-muted">
                                                #{item.number}
                                            </td>
                                            <td className={`max-w-xs px-gutter-lg py-gutter-lg align-top font-body text-body-md ${done ? "text-text-muted" : "text-okre-dark-brown"}`}>
                                                {item.title}
                                            </td>
                                            <td className="whitespace-nowrap px-gutter-lg py-gutter-lg align-top font-mono text-mono-md text-text-muted">
                                                {item.repo}
                                            </td>
                                            <td className="whitespace-nowrap px-gutter-lg py-gutter-lg align-top">
                                                <TypeChip type={item.type} />
                                            </td>
                                            <td className="whitespace-nowrap px-gutter-lg py-gutter-lg text-right align-top">
                                                <Confidence value={item.type_conf} />
                                            </td>
                                            <td className="whitespace-nowrap px-gutter-lg py-gutter-lg text-right align-top">{actions(item)}</td>
                                        </tr>
                                    );
                                })}
                            </tbody>
                        </table>
                    </section>

                    {/* ---------- phone: cards ---------- */}
                    <ul className="flex flex-col gap-gutter-md md:hidden">
                        {items.map((item) => {
                            const row = rows[key(item)];
                            return (
                                <li
                                    key={key(item)}
                                    className={`flex flex-col gap-gutter-md rounded-surface border border-border-hairline p-gutter-lg ${
                                        row?.done ? "bg-surface-subtle/60" : "bg-surface-lowest shadow-card"
                                    }`}
                                >
                                    <div className="flex items-center justify-between gap-gutter-sm">
                                        <span className="flex items-center gap-gutter-sm">
                                            <span className="whitespace-nowrap font-mono text-mono-md tabular-nums text-text-muted">
                                                #{item.number}
                                            </span>
                                            <TypeChip type={item.type} />
                                        </span>
                                        <Confidence value={item.type_conf} />
                                    </div>

                                    <h2 className={`text-pretty font-title text-title-md ${row?.done ? "text-text-muted" : "text-okre-dark-brown"}`}>
                                        {item.title}
                                    </h2>

                                    <div className="flex items-center justify-between gap-gutter-sm">
                                        <span className="truncate font-mono text-mono-md text-text-muted">{item.repo}</span>
                                        <a
                                            href={item.url}
                                            target="_blank"
                                            rel="noreferrer"
                                            aria-label={`Open ${item.repo} #${item.number} on GitHub (opens in a new tab)`}
                                            className="rounded-control p-gutter-xs text-text-muted hover:bg-surface-subtle hover:text-okre-dark-brown"
                                        >
                                            <ExternalIcon />
                                        </a>
                                    </div>

                                    {!row?.done && (
                                        <div className="border-t border-border-hairline pt-gutter-md">{actions(item)}</div>
                                    )}
                                    {row?.done && <div>{actions(item)}</div>}
                                </li>
                            );
                        })}
                    </ul>
                </>
            )}
        </>
    );
}
