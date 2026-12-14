"use client";

import Link from "next/link";
import { useActionState } from "react";
import { signUp } from "./actions";
import { Alert, BrandMark, Button, CARD, INPUT } from "@/components/ui";

export default function SignUpPage() {
    const [state, action, pending] = useActionState(signUp, null);

    return (
        <main className="grid min-h-screen place-items-center p-gutter-lg">
            <form action={action} className={`${CARD} flex w-full max-w-[400px] flex-col gap-gutter-lg`}>
                <BrandMark />
                <h1 className="font-display text-headline-md">Create an account</h1>
                <p className="text-body-sm text-muted">
                    The dashboard opens only after that email is listed in ALLOWED_EMAILS.
                </p>
                {state?.error && <Alert id="signup-error">{state.error}</Alert>}
                <label className="flex flex-col gap-gutter-xs text-label-lg">
                    Name
                    <input name="name" autoComplete="name" required className={INPUT} />
                </label>
                <label className="flex flex-col gap-gutter-xs text-label-lg">
                    Email
                    <input name="email" type="email" autoComplete="email" required aria-invalid={state?.error ? true : undefined} aria-describedby={state?.error ? "signup-error" : undefined} className={INPUT} />
                </label>
                <label className="flex flex-col gap-gutter-xs text-label-lg">
                    Password
                    <input name="password" type="password" autoComplete="new-password" required minLength={8} className={INPUT} />
                </label>
                <Button type="submit" busy={pending}>
                    Create account
                </Button>
                <p className="text-body-sm text-muted">
                    <Link href="/login" className="rounded-control text-accent underline-offset-2 hover:underline">Back to sign in</Link>
                </p>
            </form>
        </main>
    );
}