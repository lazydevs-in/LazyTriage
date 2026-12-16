"use client";

import { useActionState, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Alert, Button, CARD, Loading, PageTitle, SELECT } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { beginGitHubSignIn, clearGitHubSwitch, githubSwitchPending } from "@/lib/github-sign-in";

type AdminRepo = { full_name: string; install_url: string };

async function continueWithGitHub(_prev: { error: string } | null, _formData: FormData) {
    const message = await beginGitHubSignIn();
    return message ? { error: message } : null;
}

// Confirm claims a repository the GitHub App is already installed on and stays in the app.
// The install URL is only for a repository with no installation yet.
export default function InstallPage() {
    const router = useRouter();
    const [repos, setRepos] = useState<AdminRepo[] | null>(null);
    const [selected, setSelected] = useState("");
    const [error, setError] = useState<string | null>(null);
    const [needGitHub, setNeedGitHub] = useState(false);
    const [leaving, setLeaving] = useState(false);
    const [connecting, setConnecting] = useState(false);
    const [github, action, pending] = useActionState(continueWithGitHub, null);
    const formRef = useRef<HTMLFormElement>(null);

    useEffect(() => {
        let cancelled = false;
        api<AdminRepo[]>("/api/github/repos")
            .then((rows) => {
                if (cancelled) return;
                clearGitHubSwitch();
                setRepos(rows);
            })
            .catch((err: unknown) => {
                if (cancelled) return;
                if (err instanceof ApiError && err.status === 409) {
                    if (githubSwitchPending()) {
                        clearGitHubSwitch();
                        setNeedGitHub(true);
                        return;
                    }
                    setLeaving(true);
                    formRef.current?.requestSubmit();
                    return;
                }
                setError(err instanceof Error ? err.message : "Could not list repositories");
            });
        return () => {
            cancelled = true;
        };
    }, []);

    const chosen = repos?.find((repo) => repo.full_name === selected) ?? null;
    const showPicker = repos !== null && !needGitHub && !pending && !leaving;

    async function confirmRepo() {
        if (!chosen || connecting) return;
        setConnecting(true);
        setError(null);
        try {
            const found = await api<{ installation_id: number | null }>(
                `/api/github/installation?repo=${encodeURIComponent(chosen.full_name)}`,
            );
            if (!found.installation_id) {
                window.location.assign(chosen.install_url);
                return;
            }
            await api("/api/installs/claim", {
                method: "POST",
                body: JSON.stringify({ installation_id: found.installation_id, repo: chosen.full_name }),
            });
            router.replace("/overview");
        } catch (err: unknown) {
            setConnecting(false);
            setError(err instanceof Error ? err.message : "Could not connect the repository");
        }
    }

    return (
        <>
            <PageTitle>Connect a repository</PageTitle>

            <section className={`${CARD} flex max-w-xl flex-col gap-gutter-lg`}>
                <p className="font-body text-body-md text-text-muted">
                    Pick a repository you admin. Confirm connects it in LazyTriage when lazybot is already installed. GitHub opens only if the app is not installed on that repository.
                </p>

                {(error || github?.error) && <Alert>{error || github?.error}</Alert>}

                <form ref={formRef} action={action} hidden={!needGitHub || pending} className="flex flex-col gap-gutter-lg">
                    {needGitHub && !pending && (
                        <p className="font-body text-body-md text-okre-dark-brown">
                            This session has no GitHub account. Continue with GitHub to replace it.
                        </p>
                    )}
                    <Button type="submit" busy={pending}>
                        Continue with GitHub
                    </Button>
                </form>

                {(pending || leaving) && <Loading label="Continuing with GitHub" />}
                {repos === null && !error && !needGitHub && !pending && !leaving && (
                    <Loading label="Loading repositories" />
                )}

                {repos && showPicker && (
                    <>
                        <label className="flex flex-col gap-gutter-xs">
                            <span className="font-label text-label-sm text-okre-dark-brown">Repository</span>
                            <select
                                className={`${SELECT} w-full py-gutter-sm font-mono text-mono-md`}
                                value={selected}
                                disabled={repos.length === 0}
                                onChange={(event) => setSelected(event.target.value)}
                            >
                                <option value="">{repos.length === 0 ? "No repositories" : "Select a repository"}</option>
                                {repos.map((repo) => (
                                    <option key={repo.full_name} value={repo.full_name}>
                                        {repo.full_name}
                                    </option>
                                ))}
                            </select>
                        </label>

                        {repos.length === 0 && !error && (
                            <p className="font-body text-body-sm text-text-muted">No repositories where you are an admin.</p>
                        )}

                        <Button
                            type="button"
                            disabled={!chosen}
                            busy={connecting}
                            className="self-start"
                            onClick={() => {
                                void confirmRepo();
                            }}
                        >
                            Confirm
                        </Button>
                    </>
                )}
            </section>
        </>
    );
}
