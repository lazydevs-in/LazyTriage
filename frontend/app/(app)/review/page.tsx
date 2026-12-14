"use client";

import { useEffect, useState } from "react";
import { CHIP, TypeChip, typeLabel } from "@/components/issue-type";
import { Alert, Button, CARD, INPUT, Loading, PageTitle } from "@/components/ui";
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

type RowState = { choice: string; saving: boolean; done?: { type: string; changed: boolean }; error?: string };

const key = (item: ReviewItem) => `${item.repo}#${item.number}`;

function Confidence({ value }: { value: number | null }) {
    if (value === null) return <span className="font-mono text-mono-md text-muted">–</span>;
    return (
        <span className="flex items-center gap-gutter-sm">
            <span className="h-1.5 w-16 rounded-full bg-subtle">
                <span className="block h-1.5 rounded-full bg-okre-coral" style={{ width: `${value * 100}%` }} />
            </span>
            <span className="font-mono text-mono-md tabular-nums">{value.toFixed(2)}</span>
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
                setRows(Object.fromEntries(queue.map((i) => [key(i), { choice: i.type ?? "", saving: false }])));
            })
            .catch((err: Error) => setError(err.message));
    }, []);

    function update(k: string, patch: Partial<RowState>) {
        setRows((current) => ({ ...current, [k]: { ...current[k], ...patch } }));
    }

    async function confirm(item: ReviewItem) {
        const k = key(item);
        update(k, { saving: true, error: undefined });
        try {
            const saved = await api<{ type: string; changed: boolean }>(
                `/api/issues/${repoPath(item.repo)}/${item.number}/review`,
                { method: "POST", body: JSON.stringify({ type: rows[k].choice }) },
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
                <div className="flex flex-wrap items-center gap-gutter-sm">
                    <a
                        href={item.url}
                        target="_blank"
                        rel="noreferrer"
                        className="rounded-control px-gutter-sm py-gutter-xs text-label-lg text-accent hover:underline"
                    >
                        GitHub<span className="sr-only"> issue {item.number} (opens in a new tab)</span>
                    </a>
                    <select
                        aria-label={`Type for ${item.repo} #${item.number}`}
                        value={row.choice}
                        disabled={row.saving}
                        onChange={(e) => update(k, { choice: e.target.value, error: undefined })}
                        className={`${INPUT} w-auto py-gutter-xs`}
                    >
                        {!row.choice && <option value="">Pick a type</option>}
                        {classes.map((c) => (
                            <option key={c} value={c}>
                                {typeLabel(c)}
                            </option>
                        ))}
                    </select>
                    <Button busy={row.saving} disabled={!row.choice} onClick={() => confirm(item)} className="py-gutter-xs">
                        Confirm
                    </Button>
                </div>
                {row.error && <Alert>{row.error}</Alert>}
            </div>
        );
    }

    return (
        <>
            <div className="flex flex-wrap items-center gap-gutter-md">
                <PageTitle>Review</PageTitle>
                {items && <span className={`${CHIP} bg-okre-coral text-on-okre-coral`}>{waiting} waiting</span>}
            </div>
            <p className="-mt-gutter-lg text-body-sm text-muted">
                Least confident first. Confirm the predicted type or change it; each answer becomes training feedback.
            </p>

            {error && <Alert>{error}</Alert>}
            {!items && !error && <Loading label="Loading review queue" />}

            {items && items.length === 0 && (
                <section className={CARD}>
                    <p className="text-body-md">All caught up. lazybot is confident about everything open.</p>
                </section>
            )}

            {items && items.length > 0 && (
                <>
                    <div className={`${CARD} hidden overflow-x-auto p-0 md:block`}>
                        <table className="w-full text-left text-body-sm">
                            <thead className="bg-subtle text-label-sm text-muted">
                                <tr>
                                    <th scope="col" className="px-gutter-lg py-gutter-md">Issue</th>
                                    <th scope="col" className="px-gutter-lg py-gutter-md">Title</th>
                                    <th scope="col" className="px-gutter-lg py-gutter-md">Repository</th>
                                    <th scope="col" className="px-gutter-lg py-gutter-md">Predicted</th>
                                    <th scope="col" className="px-gutter-lg py-gutter-md">Confidence</th>
                                    <th scope="col" className="px-gutter-lg py-gutter-md">Actions</th>
                                </tr>
                            </thead>
                            <tbody>
                                {items.map((item) => (
                                    <tr key={key(item)} className="border-t border-hairline align-top transition-colors duration-150 ease-out hover:bg-subtle/50">
                                        <td className="px-gutter-lg py-gutter-md font-mono text-mono-md">#{item.number}</td>
                                        <td className="max-w-xs px-gutter-lg py-gutter-md">{item.title}</td>
                                        <td className="px-gutter-lg py-gutter-md font-mono text-mono-md text-muted">{item.repo}</td>
                                        <td className="px-gutter-lg py-gutter-md">
                                            <TypeChip type={item.type} />
                                        </td>
                                        <td className="px-gutter-lg py-gutter-md">
                                            <Confidence value={item.type_conf} />
                                        </td>
                                        <td className="px-gutter-lg py-gutter-md">{actions(item)}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>

                    <ul className="flex flex-col gap-gutter-lg md:hidden">
                        {items.map((item) => (
                            <li key={key(item)} className={`${CARD} flex flex-col gap-gutter-md`}>
                                <div className="flex items-center justify-between gap-gutter-md">
                                    <span className="font-mono text-mono-md text-muted">
                                        {item.repo} #{item.number}
                                    </span>
                                    <TypeChip type={item.type} />
                                </div>
                                <p className="text-body-md">{item.title}</p>
                                <Confidence value={item.type_conf} />
                                {actions(item)}
                            </li>
                        ))}
                    </ul>
                </>
            )}
        </>
    );
}