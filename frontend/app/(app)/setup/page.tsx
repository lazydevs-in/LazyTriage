"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { Alert, CARD, Loading, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";

const WORKING = "Saving the installation and reading existing issues";

// GitHub sends people back here after they install the app. The logic is unchanged
// except that the finished install now lands on the dashboard at /overview.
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
            .then(() => router.replace("/overview"))
            .catch((err: Error) => setError(err.message));
    }, [params, router]);

    return error ? <Alert>{error}</Alert> : <Loading label={WORKING} />;
}

export default function SetupPage() {
    return (
        <>
            <PageTitle>Setting up</PageTitle>
            <section className={`${CARD} flex max-w-xl flex-col gap-gutter-lg`}>
                <Suspense fallback={<Loading label={WORKING} />}>
                    <ClaimInstall />
                </Suspense>
            </section>
        </>
    );
}
