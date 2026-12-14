import { CARD, PageTitle } from "@/components/ui";

export default function OverviewPage() {
    return (
        <>
            <PageTitle>Overview</PageTitle>
            <section className={CARD}>
                <p className="text-body-md">You are signed in. The overview tiles arrive in Step 10.2.</p>
            </section>
        </>
    );
}