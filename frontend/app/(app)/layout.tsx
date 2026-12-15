
"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Alert, BrandMark, Loading } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

const NAV = [
    { href: "/", label: "Overview", short: "Overview" },
    { href: "/review", label: "Review", short: "Review" },
    { href: "/repos", label: "Repositories", short: "Repos" },
    { href: "/models", label: "Models", short: "Models" },
    { href: "/activity", label: "Activity", short: "Activity" },
    { href: "/install", label: "Connect", short: "Connect" },
];

function isActive(pathname: string, href: string) {
    return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

export default function AppLayout({
    children,
}: {
    children: React.ReactNode;
}) {
    const pathname = usePathname();
    const router = useRouter();

    const [user, setUser] = useState<string | null>(null);
    const [waiting, setWaiting] = useState<number | null>(null);
    const [blocked, setBlocked] = useState<string | null>(null);

    useEffect(() => {
        api<{ user: string }>("/api/me")
            .then((me) => setUser(me.user))
            .catch((err: unknown) => {
                if (err instanceof ApiError && err.status !== 401) {
                    setBlocked(err.message);
                    return;
                }

                router.replace("/login");
            });
    }, [router]);

    useEffect(() => {
        if (!user) return;

        api<unknown[]>("/api/review?limit=100")
            .then((rows) => setWaiting(rows.length))
            .catch(() => setWaiting(null));
    }, [user, pathname]);

    async function logout() {
        await fetch("/api/auth/sign-out", { method: "POST" });
        router.replace("/login");
    }

    if (blocked) {
        return (
            <main className="grid min-h-screen place-items-center p-gutter-lg">
                <div className="flex w-full max-w-[400px] flex-col gap-gutter-lg">
                    <Alert>{blocked}</Alert>
                    <button
                        type="button"
                        onClick={logout}
                        className="rounded-control text-label-lg text-accent"
                    >
                        Sign out
                    </button>
                </div>
            </main>
        );
    }

    if (!user) {
        return (
            <div className="grid min-h-screen place-items-center">
                <Loading label="Checking your session" />
            </div>
        );
    }

    const badge = waiting
        ? waiting >= 100
            ? "99+"
            : String(waiting)
        : null;

    const logoutButton = (
        <button
            type="button"
            onClick={logout}
            className="rounded-control px-gutter-md py-gutter-xs text-label-lg transition-colors duration-150 ease-out hover:bg-black/10"
        >
            Log out
        </button>
    );

    return (
        <div className="min-h-screen md:flex">
            <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-sidebar-edge bg-linear-to-b from-okre-dark-brown via-sidebar-mid to-okre-dark-brown text-okre-cream md:flex">
                <div className="flex h-14 items-center px-gutter-lg">
                    <BrandMark />
                </div>

                <nav
                    aria-label="Main"
                    className="flex-1 px-gutter-sm py-gutter-lg"
                >
                    <ul className="flex flex-col gap-gutter-xs">
                        {NAV.map((item) => {
                            const active = isActive(pathname, item.href);

                            return (
                                <li key={item.href}>
                                    <Link
                                        href={item.href}
                                        aria-current={active ? "page" : undefined}
                                        className={`flex items-center justify-between rounded-control px-gutter-md py-gutter-sm text-label-lg transition-colors duration-150 ease-out ${active
                                                ? "bg-okre-refurbished text-on-okre-refurbished"
                                                : "hover:bg-white/10"
                                            }`}
                                    >
                                        {item.label}

                                        {item.href === "/review" && badge && (
                                            <span className="rounded-full bg-okre-coral px-gutter-sm text-label-sm text-on-okre-coral">
                                                {badge}
                                                <span className="sr-only">
                                                    {" "}waiting
                                                </span>
                                            </span>
                                        )}
                                    </Link>
                                </li>
                            );
                        })}
                    </ul>
                </nav>

                <p className="px-gutter-lg py-gutter-lg font-mono text-mono-md text-okre-beige">
                    lazybot · online
                </p>
            </aside>

            <div className="flex min-w-0 flex-1 flex-col">
                <header className="hidden h-14 items-center justify-end gap-gutter-md border-b border-hairline bg-linear-to-r from-top-from via-top-via to-top-to px-page-margin md:flex">
                    <span className="font-mono text-mono-md text-muted">
                        {user}
                    </span>
                    {logoutButton}
                </header>

                <header className="flex h-14 items-center justify-between gap-gutter-md bg-okre-dark-brown px-gutter-lg text-okre-cream md:hidden">
                    <BrandMark />

                    <span className="flex items-center gap-gutter-sm">
                        <span className="font-mono text-mono-md text-okre-beige">
                            {user}
                        </span>
                        {logoutButton}
                    </span>
                </header>

                <main className="mx-auto flex w-full max-w-[1200px] flex-col gap-section-gap p-gutter-lg pb-24 md:p-page-margin">
                    {children}
                </main>
            </div>

            <nav
                aria-label="Main"
                className="fixed inset-x-0 bottom-0 z-10 bg-okre-dark-brown md:hidden"
            >
                <ul className="grid h-16 grid-cols-6">
                    {NAV.map((item) => {
                        const active = isActive(pathname, item.href);

                        return (
                            <li key={item.href} className="flex">
                                <Link
                                    href={item.href}
                                    aria-current={active ? "page" : undefined}
                                    className={`relative flex flex-1 items-center justify-center text-label-sm transition-colors duration-150 ease-out ${active
                                            ? "text-okre-coral"
                                            : "text-tab-idle"
                                        }`}
                                >
                                    {item.short}

                                    {item.href === "/review" && badge && (
                                        <span className="absolute top-2 right-2 h-2 w-2 rounded-full bg-okre-coral">
                                            <span className="sr-only">
                                                {badge} waiting
                                            </span>
                                        </span>
                                    )}
                                </Link>
                            </li>
                        );
                    })}
                </ul>
            </nav>
        </div>
    );
}
