"use server";

import { redirect } from "next/navigation";
import { auth } from "@/lib/auth/server";

export async function signInWithGitHub(_prev: { error: string } | null, _formData: FormData) {
    const { data, error } = await auth.signIn.social({
        provider: "github",
        callbackURL: "/install",
        scopes: ["read:user", "user:email", "repo"],
    });
    if (error || !data?.url) return { error: "Could not start GitHub sign-in" };
    redirect(data.url);
}
