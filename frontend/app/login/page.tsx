"use client";

import Link from "next/link";
import { useActionState } from "react";
import { signIn } from "./actions";
import { Alert, BrandMark, Button, CARD, INPUT } from "@/components/ui";

export default function LoginPage() {
    const [state, action, pending] = useActionState(signIn, null);

    return (
        <main className="grid min-h-screen place-items-center p-gutter-lg">
            <form action={action} className={`${CARD} flex w-full max-w-[400px] flex-col gap-gutter-lg`}>
                <BrandMark />
                <h1 className="font-display text-headline-md">Sign in</h1>
                {state?.error && <Alert id="login-error">{state.error}</Alert>}
                <label className="flex flex-col gap-gutter-xs text-label-lg">
                    Email
                    <input
                        name="email"
                        type="email"
                        autoComplete="email"
                        required
                        aria-invalid={state?.error ? true : undefined}
                        aria-describedby={state?.error ? "login-error" : undefined}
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
                        aria-invalid={state?.error ? true : undefined}
                        aria-describedby={state?.error ? "login-error" : undefined}
                        className={INPUT}
                    />
                </label>
                <Button type="submit" busy={pending}>
                    Sign in
                </Button>
                <p className="text-body-sm text-muted">
                    New here? <Link href="/signup" className="rounded-control text-accent underline-offset-2 hover:underline">Create an account</Link>
                </p>
            </form>
        </main>
    );
}