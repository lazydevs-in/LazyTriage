"use client";

import { useEffect, useState } from "react";
import { when } from "@/components/activity";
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

const TITLES: Record<string, { title: string; help: string }> = {
    type: { title: "Type classifier", help: "Below the threshold an issue goes to the review queue." },
    severity: { title: "Severity classifier", help: "Severity is only a suggestion in the comment." },
};

function metricsText(metrics: Record<string, unknown>): string {
    const numbers = Object.entries(metrics).filter(([, v]) => typeof v === "number");
    return numbers.length ? numbers.map(([k, v]) => `${k} ${v}`).join(" · ") : "–";
}

function ModelCard({ model }: { model: Loaded }) {
    const info = TITLES[model.task] ?? { title: model.task, help: "" };
    return (
        <section className={`${CARD} flex flex-col gap-gutter-lg`} aria-labelledby={`model-${model.task}`}>
            <div className="flex items-center justify-between gap-gutter-md">
                <h2 id={`model-${model.task}`} className="text-headline-md">{info.title}</h2>
                <span className={`${CHIP} bg-subtle font-mono text-ink`}>{model.version}</span>
            </div>
            <div className="flex flex-col gap-gutter-xs">
                <div className="flex items-center justify-between text-body-sm">
                    <span>Confidence threshold</span>
                    <span className="font-mono text-mono-md tabular-nums">{model.threshold.toFixed(2)}</span>
                </div>
                <span className="h-2 rounded-full bg-subtle" aria-hidden="true">
                    <span className="block h-2 rounded-full bg-okre-refurbished" style={{ width: `${model.threshold * 100}%` }} />
                </span>
                <p className="text-body-sm text-muted">{info.help}</p>
            </div>
            <ul className="flex flex-wrap gap-gutter-sm" aria-label="Classes">
                {model.classes.map((c) => (
                    <li key={c}>
                        {model.task === "type" ? <TypeChip type={c} /> : <span className={`${CHIP} bg-subtle text-ink`}>{c}</span>}
                    </li>
                ))}
            </ul>
        </section>
    );
}

export default function ModelsPage() {
    const [data, setData] = useState<ModelsInfo | null>(null);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        api<ModelsInfo>("/api/models").then(setData).catch((err: Error) => setError(err.message));
    }, []);

    const fb = data?.type_feedback;

    return (
        <>
            <PageTitle>Models</PageTitle>
            {error && <Alert>{error}</Alert>}
            {!data && !error && <Loading label="Loading models" />}

            {data && fb && (
                <>
                    <div className="grid gap-section-gap lg:grid-cols-2">
                        {data.loaded.map((m) => (
                            <ModelCard key={m.task} model={m} />
                        ))}
                    </div>

                    <section className={`${CARD} flex flex-col gap-gutter-sm`} aria-labelledby="agreement">
                        <h2 id="agreement" className="text-headline-md">Reviewer agreement</h2>
                        {fb.agreement === null ? (
                            <p className="text-body-md text-muted">No reviewed issues yet.</p>
                        ) : (
                            <p className="flex items-baseline gap-gutter-md">
                                <span className="font-display text-display-lg-mobile tabular-nums text-figure md:text-display-lg">
                                    {Math.round(fb.agreement * 100)}%
                                </span>
                                <span className="text-body-md text-muted">
                                    {fb.agreed} of {fb.reviewed} reviewed issues kept the predicted type
                                </span>
                            </p>
                        )}
                        <p className="text-body-sm text-muted">
                            Biased sample: people mostly review issues the model was unsure about or labelled wrong, so this
                            number is lower than accuracy on all issues.
                        </p>
                    </section>

                    <section className={`${CARD} overflow-x-auto p-0`} aria-labelledby="history">
                        <h2 id="history" className="p-card-pad pb-gutter-md text-headline-md">Version history</h2>
                        {data.history.length === 0 ? (
                            <p className="px-card-pad pb-card-pad text-body-sm text-muted">
                                No versions recorded yet. The retraining loop (Phase 11) fills this table.
                            </p>
                        ) : (
                            <table className="w-full text-left text-body-sm">
                                <thead className="bg-subtle text-label-sm text-muted">
                                    <tr>
                                        <th scope="col" className="px-gutter-lg py-gutter-md">Task</th>
                                        <th scope="col" className="px-gutter-lg py-gutter-md">Version</th>
                                        <th scope="col" className="px-gutter-lg py-gutter-md">Metrics</th>
                                        <th scope="col" className="px-gutter-lg py-gutter-md">Status</th>
                                        <th scope="col" className="px-gutter-lg py-gutter-md">Created</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {data.history.map((v) => (
                                        <tr key={`${v.task}-${v.version}`} className="border-t border-hairline">
                                            <td className="px-gutter-lg py-gutter-md">{v.task}</td>
                                            <td className="px-gutter-lg py-gutter-md font-mono text-mono-md">{v.version}</td>
                                            <td className="px-gutter-lg py-gutter-md font-mono text-mono-md tabular-nums">{metricsText(v.metrics)}</td>
                                            <td className="px-gutter-lg py-gutter-md">
                                                {v.active ? <span className={`${CHIP} bg-refurbished-tint text-on-refurbished-tint`}>active</span> : "–"}
                                            </td>
                                            <td className="px-gutter-lg py-gutter-md font-mono text-mono-md text-muted">{when(v.created_at)}</td>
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