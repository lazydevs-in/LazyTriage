"use client";

import Link from "next/link";
import { useActionState } from "react";
import { GitHubIcon } from "@/components/icons";
import { Alert, BrandMark, Button, CARD } from "@/components/ui";
import { beginGitHubSignIn } from "@/lib/github-sign-in";

// Same sign-in logic as before; only the look changed.
async function continueWithGitHub(_prev: { error: string } | null, _formData: FormData) {
    const message = await beginGitHubSignIn();
    return message ? { error: message } : null;
}

export default function LoginPage() {
    const [github, action, pending] = useActionState(continueWithGitHub, null);

    return (
        <main className="grid min-h-screen place-items-center p-gutter-lg">
            <section aria-labelledby="login-heading" className={`${CARD} flex w-full max-w-[400px] flex-col gap-gutter-lg`}>
                <div className="flex flex-col gap-gutter-sm">
                    <Link href="/" className="self-start rounded-control">
                        <BrandMark />
                    </Link>
                    <h1 id="login-heading" className="text-balance font-headline text-headline-lg text-okre-dark-brown">
                        Sign in
                    </h1>
                    <p className="text-pretty font-body text-body-md text-text-muted">
                        A personal GitHub issue triage assistant. Continue with GitHub to open your dashboard.
                    </p>
                </div>

                {github?.error && <Alert>{github.error}</Alert>}

                <form action={action}>
                    <Button type="submit" busy={pending} className="w-full">
                        {!pending && <GitHubIcon className="h-4 w-4" />}
                        Continue with GitHub
                    </Button>
                </form>

                <p className="font-body text-body-sm text-text-muted">
                    New here?{" "}
                    <Link
                        href="/signup"
                        className="rounded-control font-label text-label-lg text-okre-refurbished underline-offset-2 hover:text-okre-dark-brown hover:underline"
                    >
                        Create an account
                    </Link>
                </p>
            </section>
        </main>
    );
}
