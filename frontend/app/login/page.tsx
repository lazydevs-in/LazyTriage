"use client";

import Link from "next/link";
import { useActionState } from "react";
import { beginGitHubSignIn } from "@/lib/github-sign-in";
import { Alert, BrandMark, Button, CARD } from "@/components/ui";

async function continueWithGitHub(_prev: { error: string } | null, _formData: FormData) {
    const message = await beginGitHubSignIn();
    return message ? { error: message } : null;
}

export default function LoginPage() {
    const [github, action, pending] = useActionState(continueWithGitHub, null);

    return (
        <main className="grid min-h-screen place-items-center p-gutter-lg">
            <div className={`${CARD} flex w-full max-w-[400px] flex-col gap-gutter-lg`}>
                <BrandMark />
                <h1 className="font-display text-headline-md">Sign in</h1>
                {github?.error && <Alert>{github.error}</Alert>}
                <form action={action}>
                    <Button type="submit" busy={pending} className="w-full">Continue with GitHub</Button>
                </form>
                <p className="text-body-sm text-muted">
                    New here? <Link href="/signup" className="rounded-control text-accent underline-offset-2 hover:underline">Create an account</Link>
                </p>
            </div>
        </main>
    );
}
