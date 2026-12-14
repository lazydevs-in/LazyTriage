"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Alert, BrandMark, Button, CARD, INPUT } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

type Problem = "invalid" | "locked" | "server" | null;

const MESSAGES = {
    invalid: "Invalid username or password",
    locked: "Too many attempts, try again in 15 minutes",
    server: "Could not reach the server. Is the backend running?",
};

export default function LoginPage() {
    const router = useRouter();
    const [problem, setProblem] = useState<Problem>(null);
    const [busy, setBusy] = useState(false);

    async function submit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        setBusy(true);
        setProblem(null);
        try {
            await api("/api/login", {
                method: "POST",
                body: JSON.stringify({ username: form.get("username"), password: form.get("password") }),
            });
            router.replace("/");
        } catch (err) {
            const status = err instanceof ApiError ? err.status : 0;
            setProblem(status === 401 ? "invalid" : status === 429 ? "locked" : "server");
            setBusy(false);
        }
    }

    const invalid = problem === "invalid";

    return (
        <main className="grid min-h-screen place-items-center p-gutter-lg">
            <form onSubmit={submit} className={`${CARD} flex w-full max-w-[400px] flex-col gap-gutter-lg`}>
                <BrandMark />
                <h1 className="font-display text-headline-md">Sign in</h1>
                {problem && <Alert id="login-error">{MESSAGES[problem]}</Alert>}
                <label className="flex flex-col gap-gutter-xs text-label-lg">
                    Username
                    <input
                        name="username"
                        autoComplete="username"
                        required
                        maxLength={100}
                        aria-invalid={invalid || undefined}
                        aria-describedby={problem ? "login-error" : undefined}
                        className={INPUT}
                    />
                </label>
                <label className="flex flex-col gap-gutter-xs text-label-lg">
                    Password
                    <input
                        name="password"
                        type="password"
                        autoComplete="current-password"
                        required
                        maxLength={200}
                        aria-invalid={invalid || undefined}
                        aria-describedby={problem ? "login-error" : undefined}
                        className={INPUT}
                    />
                </label>
                <Button type="submit" busy={busy} disabled={problem === "locked"}>
                    Sign in
                </Button>
            </form>
        </main>
    );
}