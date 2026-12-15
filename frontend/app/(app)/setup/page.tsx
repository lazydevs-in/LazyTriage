"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Alert, Loading } from "@/components/ui";
import { api } from "@/lib/api";

function ClaimInstall() {
    const params = useSearchParams();
    const router = useRouter();
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        const installationId = Number(params.get("installation_id"));
        const repo = params.get("state");
        if (!installationId) {
            setError("GitHub did not return an installation id. Set the app Setup URL to this page and install again.");
            return;
        }
        api("/api/installs/claim", {
            method: "POST",
            body: JSON.stringify({ installation_id: installationId, repo }),
        })
            .then(() => router.replace("/"))
            .catch((err: Error) => setError(err.message));
    }, [params, router]);

    return error ? <Alert>{error}</Alert> : <Loading label="Saving the installation and reading existing issues" />;
}

export default function SetupPage() {
    return (
        <Suspense fallback={<Loading label="Saving the installation and reading existing issues" />}>
            <ClaimInstall />
        </Suspense>
    );
}
