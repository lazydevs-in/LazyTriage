"use client";

import { useActionState, useEffect, useRef, useState } from "react";
import { Alert, Button, CARD, Loading, PageTitle, SELECT } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { beginGitHubSignIn, clearGitHubSwitch, githubSwitchPending } from "@/lib/github-sign-in";

type AdminRepo = { full_name: string; install_url: string };

async function continueWithGitHub(_prev: { error: string } | null, _formData: FormData) {
    const message = await beginGitHubSignIn();
    return message ? { error: message } : null;
}

// The logic below is unchanged from the original page; only the markup and classes were restyled.
export default function InstallPage() {
    const [repos, setRepos] = useState<AdminRepo[] | null>(null);
    const [selected, setSelected] = useState("");
    const [error, setError] = useState<string | null>(null);
    const [needGitHub, setNeedGitHub] = useState(false);
    const [leaving, setLeaving] = useState(false);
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

    return (
        <>
            <PageTitle>Connect a repository</PageTitle>

            <section className={`${CARD} flex max-w-xl flex-col gap-gutter-lg`}>
                <p className="font-body text-body-md text-text-muted">
                    Pick a repository you admin. Confirm opens GitHub so you can install lazybot on that repository.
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
                            className="self-start"
                            onClick={() => {
                                if (chosen) window.location.assign(chosen.install_url);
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
