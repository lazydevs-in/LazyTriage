"use client";

import { signInWithGitHub } from "@/app/login/actions";

const SWITCH = "lazytriage.github-switch";

export function githubSwitchPending(): boolean {
    return sessionStorage.getItem(SWITCH) === "1";
}

export function clearGitHubSwitch(): void {
    sessionStorage.removeItem(SWITCH);
}

function isRedirect(err: unknown): boolean {
    return typeof err === "object" && err !== null && "digest" in err
        && String((err as { digest?: unknown }).digest).startsWith("NEXT_REDIRECT");
}

export async function beginGitHubSignIn(): Promise<string | null> {
    sessionStorage.setItem(SWITCH, "1");
    const signedOut = await fetch("/api/auth/sign-out", { method: "POST" });
    if (signedOut.status >= 500) {
        sessionStorage.removeItem(SWITCH);
        return "Could not start GitHub sign-in";
    }
    try {
        const result = await signInWithGitHub(null, new FormData());
        if (result?.error) {
            sessionStorage.removeItem(SWITCH);
            return result.error;
        }
        return null;
    } catch (err) {
        if (isRedirect(err)) throw err;
        sessionStorage.removeItem(SWITCH);
        return "Could not start GitHub sign-in";
    }
}
