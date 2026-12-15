"use client";

import Link from "next/link";
import { useEffect, useId, useState } from "react";
import { CHIP } from "@/components/issue-type";
import { Alert, Button, CARD, INPUT, Loading, PageTitle } from "@/components/ui";
import { api, repoPath } from "@/lib/api";

type RepoSettings = {
    repo: string;
    enabled: boolean;
    dry_run: boolean;
    dup_threshold: number;
    team_min_score: number;
    teams: Record<string, string>;
    path_rules: [string, string][];
    sheet_url: string;
    sheet_error: string | null;
};

type Draft = Omit<RepoSettings, "repo" | "teams" | "sheet_error"> & { teams: { name: string; description: string }[] };
type Patch = Partial<Omit<RepoSettings, "repo">>;

const TEAM_NAME = /^[a-z0-9][a-z0-9_-]{0,49}$/;

function toDraft(s: RepoSettings): Draft {
    return {
        enabled: s.enabled,
        dry_run: s.dry_run,
        dup_threshold: s.dup_threshold,
        team_min_score: s.team_min_score,
        teams: Object.entries(s.teams).map(([name, description]) => ({ name, description })),
        path_rules: s.path_rules.map(([glob, team]) => [glob, team]),
        sheet_url: s.sheet_url ?? "",
    };
}

function changes(saved: RepoSettings, draft: Draft): Patch {
    const next: Patch = {
        ...draft,
        teams: Object.fromEntries(draft.teams.map((t) => [t.name, t.description])),
    };
    const patch: Patch = {};
    for (const field of Object.keys(next) as (keyof Patch)[]) {
        if (JSON.stringify(next[field]) !== JSON.stringify(saved[field])) {
            Object.assign(patch, { [field]: next[field] });
        }
    }
    return patch;
}

function problems(draft: Draft): string[] {
    const out: string[] = [];
    const names = draft.teams.map((t) => t.name);
    draft.teams.forEach((t, i) => {
        if (!TEAM_NAME.test(t.name)) out.push(`Team ${i + 1}: name must be a-z, 0-9, - or _ (start with a letter or digit).`);
        if (names.indexOf(t.name) !== i) out.push(`Team ${t.name} is listed twice.`);
        if (!t.description.trim() || t.description.length > 500) out.push(`Team ${t.name || i + 1}: description must be 1-500 characters.`);
    });
    draft.path_rules.forEach(([glob, team], i) => {
        if (!glob.trim() || glob.length > 200) out.push(`Rule ${i + 1}: pattern must be 1-200 characters.`);
        if (!names.includes(team)) out.push(`Rule ${i + 1}: pick a team that exists.`);
    });
    return out;
}

function Switch({ label, help, checked, onChange }: { label: string; help: string; checked: boolean; onChange: (v: boolean) => void }) {
    const id = useId();
    return (
        <div className="flex items-start justify-between gap-gutter-lg">
            <div>
                <p id={`${id}-label`} className="text-label-lg">{label}</p>
                <p id={`${id}-help`} className="text-body-sm text-muted">{help}</p>
            </div>
            <button
                type="button"
                role="switch"
                aria-checked={checked}
                aria-labelledby={`${id}-label`}
                aria-describedby={`${id}-help`}
                onClick={() => onChange(!checked)}
                className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors duration-150 ease-out ${checked ? "bg-okre-refurbished" : "bg-hairline"
                    }`}
            >
                <span
                    aria-hidden="true"
                    className={`inline-block h-4 w-4 rounded-full bg-white transition-transform duration-150 ease-out ${checked ? "translate-x-6" : "translate-x-1"
                        }`}
                />
            </button>
        </div>
    );
}

function Slider({ label, help, value, onChange }: { label: string; help: string; value: number; onChange: (v: number) => void }) {
    const id = useId();
    return (
        <div className="flex flex-col gap-gutter-xs">
            <div className="flex items-center justify-between">
                <label htmlFor={id} className="text-label-lg">{label}</label>
                <output htmlFor={id} className="font-mono text-mono-md tabular-nums">{value.toFixed(2)}</output>
            </div>
            <input
                id={id}
                type="range"
                min={0}
                max={1}
                step={0.01}
                value={value}
                aria-describedby={`${id}-help`}
                onChange={(e) => onChange(Number(e.target.value))}
                className="w-full accent-okre-refurbished"
            />
            <p id={`${id}-help`} className="text-body-sm text-muted">{help}</p>
        </div>
    );
}

function RepoCard({ initial }: { initial: RepoSettings }) {
    const [saved, setSaved] = useState(initial);
    const [draft, setDraft] = useState(() => toDraft(initial));
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [notice, setNotice] = useState<string | null>(null);

    const patch = changes(saved, draft);
    const dirty = Object.keys(patch).length > 0;
    const teamNames = draft.teams.map((t) => t.name).filter(Boolean);

    function set(next: Partial<Draft>) {
        setDraft((d) => ({ ...d, ...next }));
        setNotice(null);
    }

    async function save() {
        const found = problems(draft);
        if (found.length) {
            setError(found.join(" "));
            return;
        }
        setSaving(true);
        setError(null);
        try {
            const fresh = await api<RepoSettings>(`/api/repos/${repoPath(saved.repo)}`, {
                method: "PATCH",
                body: JSON.stringify(patch),
            });
            setSaved(fresh);
            setDraft(toDraft(fresh));
            setNotice("Saved");
        } catch (err) {
            setError((err as Error).message);
        } finally {
            setSaving(false);
        }
    }

    return (
        <section className={`${CARD} flex flex-col gap-section-gap`} aria-labelledby={`repo-${saved.repo}`}>
            <div className="flex flex-wrap items-center justify-between gap-gutter-md">
                <h2 id={`repo-${saved.repo}`} className="font-mono text-title-md">{saved.repo}</h2>
                {draft.dry_run && <span className={`${CHIP} bg-okre-beige text-on-okre-beige`}>dry run</span>}
            </div>

            <label className="flex flex-col gap-gutter-xs text-label-lg">
                Google Sheet link
                <input
                    value={draft.sheet_url}
                    onChange={(e) => set({ sheet_url: e.target.value })}
                    placeholder="https://docs.google.com/spreadsheets/d/..."
                    className={INPUT}
                />
                <span className="text-body-sm text-muted">Share the sheet with the service account as Editor. A sheet problem does not undo labels or comments.</span>
                {saved.sheet_error && <span className="text-body-sm text-alert-ink">{saved.sheet_error}</span>}
            </label>

            <div className="flex flex-col gap-gutter-lg">
                <Switch label="Enabled" help="Triage new issues in this repository." checked={draft.enabled} onChange={(v) => set({ enabled: v })} />
                <Switch label="Dry run" help="Log what lazybot would do without touching GitHub." checked={draft.dry_run} onChange={(v) => set({ dry_run: v })} />
            </div>

            <div className="flex flex-col gap-gutter-lg">
                <Slider label="Duplicate threshold" help="Show possibly related issues at or above this similarity." value={draft.dup_threshold} onChange={(v) => set({ dup_threshold: v })} />
                <Slider label="Team match minimum" help="Suggest a team from descriptions only at or above this score." value={draft.team_min_score} onChange={(v) => set({ team_min_score: v })} />
            </div>

            <fieldset className="flex flex-col gap-gutter-md">
                <legend className="mb-gutter-sm text-title-md">Teams</legend>
                {draft.teams.length === 0 && <p className="text-body-sm text-muted">No teams yet.</p>}
                {draft.teams.map((team, i) => (
                    <div key={i} className="grid gap-gutter-sm sm:grid-cols-[10rem_1fr_auto]">
                        <input
                            aria-label={`Team ${i + 1} name`}
                            value={team.name}
                            maxLength={50}
                            aria-invalid={!TEAM_NAME.test(team.name) || undefined}
                            onChange={(e) => set({ teams: draft.teams.map((t, j) => (j === i ? { ...t, name: e.target.value } : t)) })}
                            className={`${INPUT} font-mono`}
                            placeholder="backend"
                        />
                        <input
                            aria-label={`Team ${i + 1} description`}
                            value={team.description}
                            maxLength={500}
                            aria-invalid={!team.description.trim() || undefined}
                            onChange={(e) => set({ teams: draft.teams.map((t, j) => (j === i ? { ...t, description: e.target.value } : t)) })}
                            className={INPUT}
                            placeholder="API, database and auth"
                        />
                        <Button kind="text" onClick={() => set({ teams: draft.teams.filter((_, j) => j !== i) })}>
                            Remove<span className="sr-only"> team {team.name || i + 1}</span>
                        </Button>
                    </div>
                ))}
                <Button kind="secondary" className="self-start" disabled={draft.teams.length >= 50} onClick={() => set({ teams: [...draft.teams, { name: "", description: "" }] })}>
                    Add team
                </Button>
            </fieldset>

            <fieldset className="flex flex-col gap-gutter-md">
                <legend className="mb-gutter-sm text-title-md">Path rules</legend>
                <p className="text-body-sm text-muted">Matched against file paths mentioned in the issue. The last matching rule wins, like CODEOWNERS.</p>
                {draft.path_rules.map(([glob, team], i) => (
                    <div key={i} className="grid items-center gap-gutter-sm sm:grid-cols-[1fr_auto_10rem_auto]">
                        <input
                            aria-label={`Rule ${i + 1} pattern`}
                            value={glob}
                            maxLength={200}
                            aria-invalid={!glob.trim() || undefined}
                            onChange={(e) => set({ path_rules: draft.path_rules.map((r, j) => (j === i ? [e.target.value, r[1]] : r)) })}
                            className={`${INPUT} font-mono`}
                            placeholder="backend/*"
                        />
                        <span aria-hidden="true" className="text-muted">→</span>
                        <select
                            aria-label={`Rule ${i + 1} team`}
                            value={team}
                            aria-invalid={!teamNames.includes(team) || undefined}
                            onChange={(e) => set({ path_rules: draft.path_rules.map((r, j) => (j === i ? [r[0], e.target.value] : r)) })}
                            className={INPUT}
                        >
                            {!teamNames.includes(team) && <option value={team}>{team || "Pick a team"}</option>}
                            {teamNames.map((name) => (
                                <option key={name} value={name}>{name}</option>
                            ))}
                        </select>
                        <Button kind="text" onClick={() => set({ path_rules: draft.path_rules.filter((_, j) => j !== i) })}>
                            Remove<span className="sr-only"> rule {i + 1}</span>
                        </Button>
                    </div>
                ))}
                <Button
                    kind="secondary"
                    className="self-start"
                    disabled={teamNames.length === 0 || draft.path_rules.length >= 200}
                    onClick={() => set({ path_rules: [...draft.path_rules, ["", teamNames[0]]] })}
                >
                    Add rule
                </Button>
            </fieldset>

            {error && <Alert>{error}</Alert>}
            <div className="flex items-center gap-gutter-md">
                <Button busy={saving} disabled={!dirty} onClick={save}>
                    Save
                </Button>
                {dirty && !saving && (
                    <Button kind="text" onClick={() => { setDraft(toDraft(saved)); setError(null); }}>
                        Discard changes
                    </Button>
                )}
                {notice && <span role="status" className="text-body-sm text-muted">{notice}</span>}
            </div>
        </section>
    );
}

export default function ReposPage() {
    const [repos, setRepos] = useState<RepoSettings[] | null>(null);
    const [account, setAccount] = useState<string | null>(null);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        api<RepoSettings[]>("/api/repos").then(setRepos).catch((err: Error) => setError(err.message));
        api<{ email: string | null }>("/api/sheet-account").then((body) => setAccount(body.email)).catch(() => setAccount(null));
    }, []);

    return (
        <>
            <PageTitle>Repositories</PageTitle>
            {error && <Alert>{error}</Alert>}
            {!repos && !error && <Loading label="Loading repositories" />}
            {account && <p className="text-body-sm text-muted">Share each sheet with {account} as Editor.</p>}
            {repos && repos.length === 0 && (
                <section className={CARD}>
                    <p className="text-body-md">No repositories yet. <Link href="/install" className="text-accent underline-offset-2 hover:underline">Install lazybot on one you admin.</Link></p>
                </section>
            )}
            <div className="grid items-start gap-section-gap lg:grid-cols-2">
                {repos?.map((r) => <RepoCard key={r.repo} initial={r} />)}
            </div>
        </>
    );
}