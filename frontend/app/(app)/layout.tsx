"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ActivityIcon, ConnectIcon, ModelsIcon, OverviewIcon, ReposIcon, ReviewIcon } from "@/components/icons";
import { Alert, BrandMark, Loading } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

const NAV = [
    { href: "/overview", label: "Overview", short: "Overview", Icon: OverviewIcon },
    { href: "/review", label: "Review", short: "Review", Icon: ReviewIcon },
    { href: "/repos", label: "Repositories", short: "Repos", Icon: ReposIcon },
    { href: "/models", label: "Models", short: "Models", Icon: ModelsIcon },
    { href: "/activity", label: "Activity", short: "Activity", Icon: ActivityIcon },
    { href: "/install", label: "Connect", short: "Connect", Icon: ConnectIcon },
];

function isActive(pathname: string, href: string) {
    return pathname === href || pathname.startsWith(`${href}/`);
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
    const pathname = usePathname();
    const router = useRouter();

    const [user, setUser] = useState<string | null>(null);
    const [waiting, setWaiting] = useState<number | null>(null);
    const [blocked, setBlocked] = useState<string | null>(null);

    // 1) Who is logged in? (401 -> go to the login page, 403 -> show the message)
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

    // 2) How many issues wait for review? (shown as a badge next to "Review")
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
                        className="rounded-control font-label text-label-lg text-okre-refurbished hover:text-okre-dark-brown"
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

    const badge = waiting ? (waiting >= 100 ? "99+" : String(waiting)) : null;

    const logoutButton = (
        <button
            type="button"
            onClick={logout}
            className="rounded-control px-gutter-sm py-gutter-xs font-label text-label-sm text-text-muted transition-colors duration-150 ease-out hover:bg-surface-subtle hover:text-okre-dark-brown"
        >
            Log out
        </button>
    );

    return (
        <div className="min-h-screen md:flex">
            {/* ---------- desktop sidebar (240px) ---------- */}
            <aside className="sticky top-0 hidden h-screen w-[240px] shrink-0 flex-col justify-between bg-linear-to-b from-okre-dark-brown via-okre-light-brown to-okre-dark-brown p-gutter-lg text-on-okre-dark-brown md:flex">
                <div className="flex flex-col gap-section-gap">
                    <Link
                        href="/overview"
                        className="rounded-control px-gutter-sm py-gutter-xs focus-visible:outline-okre-coral"
                    >
                        <BrandMark className="text-okre-cream" />
                    </Link>

                    <nav aria-label="Main">
                        <ul className="flex flex-col gap-gutter-xs">
                            {NAV.map(({ href, label, Icon }) => {
                                const active = isActive(pathname, href);

                                return (
                                    <li key={href}>
                                        <Link
                                            href={href}
                                            aria-current={active ? "page" : undefined}
                                            className={`flex items-center justify-between gap-gutter-md rounded-control px-gutter-md py-gutter-sm font-label text-label-lg transition-colors duration-150 ease-out focus-visible:outline-okre-coral ${
                                                active
                                                    ? "bg-okre-refurbished text-on-okre-refurbished"
                                                    : "text-okre-cream/85 hover:bg-okre-dark-brown/40 hover:text-okre-cream"
                                            }`}
                                        >
                                            <span className="flex items-center gap-gutter-md">
                                                <Icon />
                                                {label}
                                            </span>

                                            {href === "/review" && badge && (
                                                <span className="inline-flex items-center rounded-full bg-okre-coral px-gutter-sm py-0.5 font-mono text-mono-md tabular-nums text-on-okre-coral">
                                                    {badge}
                                                    <span className="sr-only"> waiting</span>
                                                </span>
                                            )}
                                        </Link>
                                    </li>
                                );
                            })}
                        </ul>
                    </nav>
                </div>

                <p className="px-gutter-sm font-mono text-mono-md text-okre-beige">lazybot · online</p>
            </aside>

            <div className="flex min-w-0 flex-1 flex-col">
                {/* ---------- slim top bar (desktop) ---------- */}
                <header className="hidden h-14 items-center justify-end gap-gutter-md border-b border-border-hairline bg-linear-to-r from-okre-beige via-surface-subtle to-okre-cream px-page-margin md:flex">
                    <span className="max-w-[18rem] truncate font-label text-label-sm text-okre-dark-brown">{user}</span>
                    {logoutButton}
                </header>

                {/* ---------- top bar (phone) ---------- */}
                <header className="flex h-14 items-center justify-between gap-gutter-md bg-linear-to-r from-okre-dark-brown to-okre-light-brown px-gutter-lg text-on-okre-dark-brown md:hidden">
                    <Link href="/overview" className="rounded-control focus-visible:outline-okre-coral">
                        <BrandMark className="text-okre-cream" />
                    </Link>

                    <span className="flex min-w-0 items-center gap-gutter-sm">
                        <span className="max-w-[8rem] truncate font-label text-label-sm text-okre-cream/85">{user}</span>
                        <button
                            type="button"
                            onClick={logout}
                            className="rounded-control px-gutter-sm py-gutter-xs font-label text-label-sm text-okre-cream transition-colors duration-150 ease-out hover:bg-okre-light-brown focus-visible:outline-okre-coral"
                        >
                            Log out
                        </button>
                    </span>
                </header>

                <main className="mx-auto flex w-full max-w-[1200px] flex-1 flex-col gap-gutter-lg p-gutter-lg pb-24 md:gap-section-gap md:p-page-margin">
                    {children}
                </main>
            </div>

            {/* ---------- bottom tab bar (phone) ---------- */}
            <nav
                aria-label="Main"
                className="fixed inset-x-0 bottom-0 z-20 border-t border-okre-light-brown bg-okre-dark-brown px-gutter-xs py-gutter-sm md:hidden"
            >
                <ul className="grid grid-cols-6">
                    {NAV.map(({ href, short, Icon }) => {
                        const active = isActive(pathname, href);

                        return (
                            <li key={href} className="flex">
                                <Link
                                    href={href}
                                    aria-current={active ? "page" : undefined}
                                    className={`relative flex flex-1 flex-col items-center justify-center gap-gutter-xs rounded-control py-gutter-xs font-label text-[12px] leading-4 font-medium transition-colors duration-150 ease-out focus-visible:outline-okre-coral ${
                                        active ? "text-okre-coral" : "text-okre-cream/80"
                                    }`}
                                >
                                    <Icon />
                                    {short}

                                    {href === "/review" && badge && (
                                        <span className="absolute top-0 right-[22%] h-2 w-2 rounded-full bg-okre-coral">
                                            <span className="sr-only">{badge} waiting</span>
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
