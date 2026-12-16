"use client";

import { useEffect, useState } from "react";
import { isoDay } from "@/components/activity";
import { CHIP, TypeChip } from "@/components/issue-type";
import { Alert, CARD, Loading, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";

type Loaded = { task: string; version: string; threshold: number; classes: string[] };
type Version = { task: string; version: string; metrics: Record<string, unknown>; active: boolean; created_at: string };
type ModelsInfo = {
    loaded: Loaded[];
    history: Version[];
    type_feedback: { reviewed: number; agreed: number; agreement: number | null };
};

const TITLES: Record<string, { title: string; name: string; help: string; bar: string }> = {
    type: {
        title: "Type classifier",
        name: "Type classification",
        help: "Below the threshold an issue goes to the review queue.",
        bar: "bg-okre-refurbished",
    },
    severity: {
        title: "Severity classifier",
        name: "Severity classification",
        help: "Severity is only a suggestion in the comment.",
        bar: "bg-okre-blue",
    },
};

function metricsText(metrics: Record<string, unknown>): string {
    const numbers = Object.entries(metrics).filter(([, v]) => typeof v === "number");
    return numbers.length ? numbers.map(([k, v]) => `${k} ${v}`).join(" · ") : "–";
}

function ModelCard({ model }: { model: Loaded }) {
    const info = TITLES[model.task] ?? { title: model.task, name: model.task, help: "", bar: "bg-okre-refurbished" };
    return (
        <article className={`${CARD} flex h-full flex-col gap-gutter-lg`} aria-labelledby={`model-${model.task}`}>
            <header className="flex items-center justify-between gap-gutter-md">
                <h2 id={`model-${model.task}`} className="font-headline text-headline-md text-okre-dark-brown">
                    {info.title}
                </h2>
                <span className="font-mono text-mono-md tabular-nums text-text-muted">{model.version}</span>
            </header>

            <div className="flex flex-col gap-gutter-sm">
                <div className="flex items-center justify-between">
                    <span className="font-label text-label-sm text-text-muted">Confidence threshold</span>
                    <span className="font-mono text-mono-md tabular-nums text-okre-dark-brown">
                        {model.threshold.toFixed(2)}
                    </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-surface-subtle" aria-hidden="true">
                    <div className={`h-full rounded-full ${info.bar}`} style={{ width: `${model.threshold * 100}%` }} />
                </div>
                {info.help && <p className="font-body text-body-sm text-text-muted">{info.help}</p>}
            </div>

            <div className="flex flex-col gap-gutter-sm">
                <span className="font-label text-label-sm text-text-muted">Classes</span>
                <ul className="flex flex-wrap items-center gap-gutter-sm" aria-label="Classes">
                    {model.classes.map((c) => (
                        <li key={c}>
                            {model.task === "type" ? (
                                <TypeChip type={c} />
                            ) : (
                                <span className={`${CHIP} bg-surface-subtle text-okre-dark-brown`}>{c}</span>
                            )}
                        </li>
                    ))}
                </ul>
            </div>
        </article>
    );
}

export default function ModelsPage() {
    const [data, setData] = useState<ModelsInfo | null>(null);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        api<ModelsInfo>("/api/models")
            .then(setData)
            .catch((err: Error) => setError(err.message));
    }, []);

    const fb = data?.type_feedback;
    // Only show the Metrics column when at least one version actually has numbers
    const hasMetrics = !!data?.history.some((v) => Object.values(v.metrics).some((m) => typeof m === "number"));

    return (
        <>
            <PageTitle>Models</PageTitle>
            {error && <Alert>{error}</Alert>}
            {!data && !error && <Loading label="Loading models" />}

            {data && fb && (
                <>
                    <div className="grid items-stretch gap-gutter-lg md:gap-section-gap lg:grid-cols-2">
                        {data.loaded.map((m) => (
                            <ModelCard key={m.task} model={m} />
                        ))}
                    </div>

                    <section className={`${CARD} flex flex-col gap-gutter-sm`} aria-labelledby="agreement">
                        <h2 id="agreement" className="font-headline text-headline-md text-okre-dark-brown">
                            Reviewer agreement
                        </h2>
                        {fb.agreement === null ? (
                            <p className="font-body text-body-md text-text-muted">No reviewed issues yet.</p>
                        ) : (
                            <p className="flex flex-wrap items-baseline gap-gutter-md">
                                <span className="font-display text-display-lg-mobile tabular-nums text-okre-refurbished md:text-display-lg">
                                    {Math.round(fb.agreement * 100)}%
                                </span>
                                <span className="font-body text-body-md text-okre-dark-brown">
                                    of <span className="tabular-nums">{fb.reviewed}</span> reviewed issues kept the
                                    model&apos;s type
                                </span>
                            </p>
                        )}
                        <p className="text-pretty font-body text-body-sm text-text-muted">
                            Only reviewed issues are counted, so this skews toward hard cases
                        </p>
                    </section>

                    <section
                        className="overflow-x-auto rounded-surface border border-border-hairline bg-surface-lowest shadow-card"
                        aria-labelledby="history"
                    >
                        <div className="border-b border-border-hairline px-card-pad py-gutter-lg">
                            <h2 id="history" className="font-headline text-headline-md text-okre-dark-brown">
                                Version history
                            </h2>
                        </div>

                        {data.history.length === 0 ? (
                            <p className="px-card-pad py-gutter-lg font-body text-body-sm text-text-muted">
                                No versions recorded yet. The retraining loop (Phase 11) fills this table.
                            </p>
                        ) : (
                            <table className="w-full border-collapse text-left">
                                <thead>
                                    <tr className="border-b border-border-hairline bg-surface-subtle">
                                        <th scope="col" className="px-card-pad py-gutter-md font-label text-label-sm text-text-muted">Task</th>
                                        <th scope="col" className="px-card-pad py-gutter-md font-label text-label-sm text-text-muted">Version</th>
                                        {hasMetrics && (
                                            <th scope="col" className="px-card-pad py-gutter-md font-label text-label-sm text-text-muted">Metrics</th>
                                        )}
                                        <th scope="col" className="px-card-pad py-gutter-md font-label text-label-sm text-text-muted">Active</th>
                                        <th scope="col" className="px-card-pad py-gutter-md text-right font-label text-label-sm text-text-muted">Created</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-border-hairline">
                                    {data.history.map((v) => (
                                        <tr key={`${v.task}-${v.version}`}>
                                            <td className="px-card-pad py-gutter-md font-body text-body-md text-okre-dark-brown">
                                                {TITLES[v.task]?.name ?? v.task}
                                            </td>
                                            <td className="px-card-pad py-gutter-md font-mono text-mono-md tabular-nums text-okre-dark-brown">
                                                {v.version}
                                            </td>
                                            {hasMetrics && (
                                                <td className="px-card-pad py-gutter-md font-mono text-mono-md tabular-nums text-text-muted">
                                                    {metricsText(v.metrics)}
                                                </td>
                                            )}
                                            <td className="px-card-pad py-gutter-md font-label text-label-sm text-okre-refurbished">
                                                {v.active ? "Active" : <span className="text-text-muted">–</span>}
                                            </td>
                                            <td className="px-card-pad py-gutter-md text-right font-mono text-mono-md tabular-nums text-text-muted">
                                                {isoDay(v.created_at)}
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        )}
                    </section>
                </>
            )}
        </>
    );
}
