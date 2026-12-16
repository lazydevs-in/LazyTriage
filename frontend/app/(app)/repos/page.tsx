"use client";

import Link from "next/link";
import { useEffect, useId, useState } from "react";
import { ArrowRightIcon } from "@/components/icons";
import { CHIP } from "@/components/issue-type";
import { Alert, BUTTON_SMALL, Button, CARD, INPUT, Loading, PageTitle, SELECT } from "@/components/ui";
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

// A "draft" is the copy of the settings you are editing before pressing Save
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

// Only send the fields that really changed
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

function Switch({
    label,
    help,
    checked,
    onChange,
}: {
    label: string;
    help?: string;
    checked: boolean;
    onChange: (v: boolean) => void;
}) {
    const id = useId();
    return (
        <div className="flex items-start justify-between gap-gutter-lg">
            <div className="flex flex-col gap-gutter-xs">
                <p id={`${id}-label`} className="font-label text-label-lg text-okre-dark-brown">
                    {label}
                </p>
                {help && (
                    <p id={`${id}-help`} className="font-body text-body-sm text-text-muted">
                        {help}
                    </p>
                )}
            </div>
            <button
                type="button"
                role="switch"
                aria-checked={checked}
                aria-labelledby={`${id}-label`}
                aria-describedby={help ? `${id}-help` : undefined}
                onClick={() => onChange(!checked)}
                className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors duration-150 ease-out ${
                    checked ? "bg-okre-refurbished" : "bg-border-hairline"
                }`}
            >
                <span
                    aria-hidden="true"
                    className={`inline-block h-4 w-4 rounded-full bg-surface-lowest transition-transform duration-150 ease-out ${
                        checked ? "translate-x-6" : "translate-x-1"
                    }`}
                />
            </button>
        </div>
    );
}

function Slider({
    label,
    help,
    value,
    onChange,
}: {
    label: string;
    help: string;
    value: number;
    onChange: (v: number) => void;
}) {
    const id = useId();
    return (
        <div className="flex flex-col gap-gutter-sm">
            <div className="flex items-center justify-between">
                <label htmlFor={id} className="font-label text-label-lg text-okre-dark-brown">
                    {label}
                </label>
                <output htmlFor={id} className="font-mono text-mono-md tabular-nums text-okre-dark-brown">
                    {value.toFixed(2)}
                </output>
            </div>
            <input
                id={id}
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={value}
                aria-describedby={`${id}-help`}
                onChange={(e) => onChange(Number(e.target.value))}
                className="h-1.5 w-full cursor-pointer rounded-full bg-surface-subtle accent-okre-refurbished"
            />
            <p id={`${id}-help`} className="font-body text-body-sm text-text-muted">
                {help}
            </p>
        </div>
    );
}

const SECTION = "flex flex-col gap-gutter-md border-t border-border-hairline pt-gutter-lg";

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
        <section className={`${CARD} flex w-full min-w-0 flex-col gap-gutter-lg`} aria-labelledby={`repo-${saved.repo}`}>
            <header className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-border-hairline pb-gutter-md">
                <h2 id={`repo-${saved.repo}`} className="break-all font-mono text-mono-md text-okre-dark-brown">
                    {saved.repo}
                </h2>
                {draft.dry_run && <span className={`${CHIP} bg-okre-beige text-on-okre-beige`}>dry run</span>}
            </header>

            <div className="grid items-start gap-x-section-gap gap-y-gutter-lg lg:grid-cols-2">
                <Switch label="Enabled" checked={draft.enabled} onChange={(v) => set({ enabled: v })} />
                <Switch
                    label="Dry run"
                    help="Dry run logs what lazybot would do without touching GitHub"
                    checked={draft.dry_run}
                    onChange={(v) => set({ dry_run: v })}
                />
                <Slider
                    label="Duplicate threshold"
                    help="Show possibly related issues at or above this similarity."
                    value={draft.dup_threshold}
                    onChange={(v) => set({ dup_threshold: v })}
                />
                <Slider
                    label="Team match minimum"
                    help="Suggest a team from descriptions only at or above this score."
                    value={draft.team_min_score}
                    onChange={(v) => set({ team_min_score: v })}
                />
            </div>

            <div className={SECTION}>
                <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-lg text-okre-dark-brown">Google Sheet link</span>
                    <input
                        value={draft.sheet_url}
                        maxLength={500}
                        onChange={(e) => set({ sheet_url: e.target.value })}
                        placeholder="https://docs.google.com/spreadsheets/d/..."
                        className={`${INPUT} font-mono text-mono-md`}
                    />
                    <span className="font-body text-body-sm text-text-muted">
                        Share the sheet with the service account as Editor. A sheet problem does not undo labels or comments.
                    </span>
                    {saved.sheet_error && (
                        <span role="alert" className="font-body text-body-sm text-error">
                            {saved.sheet_error}
                        </span>
                    )}
                </label>
            </div>

            <section className={SECTION} aria-labelledby={`teams-${saved.repo}`}>
                <div className="flex items-center justify-between gap-gutter-md">
                    <h3 id={`teams-${saved.repo}`} className="font-title text-title-md text-okre-dark-brown">
                        Teams
                    </h3>
                    <Button
                        kind="secondary"
                        className={BUTTON_SMALL}
                        disabled={draft.teams.length >= 50}
                        onClick={() => set({ teams: [...draft.teams, { name: "", description: "" }] })}
                    >
                        Add team
                    </Button>
                </div>

                {draft.teams.length === 0 && <p className="font-body text-body-sm text-text-muted">No teams yet.</p>}

                {draft.teams.map((team, i) => (
                    <div key={i} className="grid gap-gutter-md sm:grid-cols-[minmax(9rem,14rem)_minmax(0,1fr)_auto] sm:items-center">
                        <input
                            aria-label={`Team ${i + 1} name`}
                            value={team.name}
                            maxLength={50}
                            aria-invalid={!TEAM_NAME.test(team.name) || undefined}
                            onChange={(e) =>
                                set({ teams: draft.teams.map((t, j) => (j === i ? { ...t, name: e.target.value } : t)) })
                            }
                            className={`${INPUT} font-mono text-mono-md`}
                            placeholder="backend"
                        />
                        <input
                            aria-label={`Team ${i + 1} description`}
                            value={team.description}
                            maxLength={500}
                            aria-invalid={!team.description.trim() || undefined}
                            onChange={(e) =>
                                set({
                                    teams: draft.teams.map((t, j) => (j === i ? { ...t, description: e.target.value } : t)),
                                })
                            }
                            className={`${INPUT} text-body-sm`}
                            placeholder="API, database and auth"
                        />
                        <Button
                            kind="text"
                            className={BUTTON_SMALL}
                            onClick={() => set({ teams: draft.teams.filter((_, j) => j !== i) })}
                        >
                            Remove<span className="sr-only"> team {team.name || i + 1}</span>
                        </Button>
                    </div>
                ))}
            </section>

            <section className={SECTION} aria-labelledby={`rules-${saved.repo}`}>
                <div className="flex items-center justify-between gap-gutter-md">
                    <h3 id={`rules-${saved.repo}`} className="font-title text-title-md text-okre-dark-brown">
                        Path rules
                    </h3>
                    <Button
                        kind="secondary"
                        className={BUTTON_SMALL}
                        disabled={teamNames.length === 0 || draft.path_rules.length >= 200}
                        onClick={() => set({ path_rules: [...draft.path_rules, ["", teamNames[0]]] })}
                    >
                        Add rule
                    </Button>
                </div>

                <p className="font-body text-body-sm text-text-muted">
                    Matched against file paths mentioned in the issue. The last matching rule wins, like CODEOWNERS.
                </p>

                {draft.path_rules.map(([glob, team], i) => (
                    <div key={i} className="grid items-center gap-gutter-md sm:grid-cols-[minmax(0,1fr)_auto_minmax(9rem,14rem)_auto]">
                        <input
                            aria-label={`Rule ${i + 1} pattern`}
                            value={glob}
                            maxLength={200}
                            aria-invalid={!glob.trim() || undefined}
                            onChange={(e) =>
                                set({
                                    path_rules: draft.path_rules.map((r, j) => (j === i ? [e.target.value, r[1]] : r)),
                                })
                            }
                            className={`${INPUT} font-mono text-mono-md`}
                            placeholder="backend/*"
                        />
                        <ArrowRightIcon className="hidden h-4 w-4 text-text-muted sm:block" />
                        <select
                            aria-label={`Rule ${i + 1} team`}
                            value={team}
                            aria-invalid={!teamNames.includes(team) || undefined}
                            onChange={(e) =>
                                set({
                                    path_rules: draft.path_rules.map((r, j) => (j === i ? [r[0], e.target.value] : r)),
                                })
                            }
                            className={`${SELECT} py-gutter-sm font-mono text-mono-md aria-invalid:border-error`}
                        >
                            {!teamNames.includes(team) && <option value={team}>{team || "Pick a team"}</option>}
                            {teamNames.map((name) => (
                                <option key={name} value={name}>
                                    {name}
                                </option>
                            ))}
                        </select>
                        <Button
                            kind="text"
                            className={BUTTON_SMALL}
                            onClick={() => set({ path_rules: draft.path_rules.filter((_, j) => j !== i) })}
                        >
                            Remove<span className="sr-only"> rule {i + 1}</span>
                        </Button>
                    </div>
                ))}
            </section>

            {error && <Alert>{error}</Alert>}

            <footer className="flex items-center justify-between gap-gutter-md border-t border-border-hairline pt-gutter-lg">
                <div className="flex items-center gap-gutter-sm">
                    {dirty && !saving && (
                        <Button
                            kind="text"
                            className={BUTTON_SMALL}
                            onClick={() => {
                                setDraft(toDraft(saved));
                                setError(null);
                            }}
                        >
                            Discard changes
                        </Button>
                    )}
                    {notice && (
                        <span role="status" className="font-body text-body-sm text-okre-refurbished">
                            {notice}
                        </span>
                    )}
                </div>
                <Button busy={saving} disabled={!dirty} onClick={save}>
                    Save
                </Button>
            </footer>
        </section>
    );
}

export default function ReposPage() {
    const [repos, setRepos] = useState<RepoSettings[] | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [account, setAccount] = useState<string | null>(null);

    useEffect(() => {
        api<RepoSettings[]>("/api/repos")
            .then(setRepos)
            .catch((err: Error) => setError(err.message));
        api<{ email: string | null }>("/api/sheet-account")
            .then((body) => setAccount(body.email))
            .catch(() => setAccount(null));
    }, []);

    return (
        <>
            <PageTitle>Repositories</PageTitle>
            {account && (
                <p className="font-body text-body-sm text-text-muted">
                    Share each sheet with <span className="font-mono text-mono-md text-okre-dark-brown">{account}</span> as Editor.
                </p>
            )}
            {error && <Alert>{error}</Alert>}
            {!repos && !error && <Loading label="Loading repositories" />}
            {repos && repos.length === 0 && (
                <section className={CARD}>
                    <p className="font-body text-body-md text-okre-dark-brown">
                        No repositories yet.{" "}
                        <Link
                            href="/install"
                            className="rounded-control font-label text-label-lg text-okre-refurbished underline-offset-2 hover:text-okre-dark-brown hover:underline"
                        >
                            Install lazybot on one you admin.
                        </Link>
                    </p>
                </section>
            )}
            <div className="grid w-full grid-cols-1 items-start gap-section-gap">
                {repos?.map((r) => (
                    <RepoCard key={r.repo} initial={r} />
                ))}
            </div>
        </>
    );
}
